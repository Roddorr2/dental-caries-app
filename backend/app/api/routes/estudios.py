"""
estudios.py
===========
Router FastAPI para los recursos Estudio e Imagen.

Endpoints:
    GET  /estudios                          → listar estudios fotográficos
    POST /estudios                          → crear estudio
    GET  /estudios/{id}                     → obtener estudio con imágenes
    POST /estudios/{id}/imagenes            → agregar imagen
    POST /estudios/{id}/analisis            → solicitar análisis IA (CDSS)
"""

import hashlib
import io
import logging
import re
from datetime import datetime, timezone
from pathlib import Path
from uuid import UUID, uuid4

from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, HTTPException, UploadFile, status
from PIL import Image, UnidentifiedImageError
from pydantic import ValidationError
from app.infrastructure.ml.worker import ejecutar_inferencia

from app.api.schemas.estudio_schemas import (
    EstudioCreate,
    EstudioListItemResponse,
    EstudioResponse,
    ImagenCreate,
    ImagenResponse,
)
from app.api.schemas.inferencia_schemas import InferenciaResponse, SolicitarAnalisisRequest
from app.application.commands.cargar_estudio import AgregarImagenCommand, CargarEstudioCommand
from app.application.commands.solicitar_analisis import SolicitarAnalisisIACommand
from app.application.handlers.cargar_estudio import AgregarImagenHandler, CargarEstudioHandler
from app.application.handlers.solicitar_analisis import SolicitarAnalisisIAHandler
from app.core.config.dependencies import (
    DBSession,
    get_estudio_repository,
    get_image_storage,
    get_inferencia_repository,
    get_modelo_repository,
    get_paciente_repository,
)
from app.core.security.error_humanizer import humanize_domain_error
from app.domain.estudios.value_objects import EstudioId
from app.domain.shared.domain_exception import DomainException
from app.infrastructure.database.models.diagnostico_model import ModeloMLORM
from app.infrastructure.database.models.estudio_model import EstudioORM, ImagenIntraoralORM
from app.infrastructure.database.models.paciente_model import PacienteORM
from app.infrastructure.repositories.estudio_repo import SQLAlchemyEstudioRepository
from app.infrastructure.repositories.inferencia_repo import SQLAlchemyInferenciaRepository
from app.infrastructure.repositories.modelo_repo import SQLAlchemyModeloMLRepository
from app.infrastructure.repositories.paciente_repo import SQLAlchemyPacienteRepository
from app.infrastructure.storage.neon_image_storage import ImageStorageError, NeonImageStorage

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/estudios", tags=["Estudios"])

_UUID_PREFIX_RE = re.compile(
    r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}_"
)
_ALLOWED_CONTENT_TYPES = {"image/jpeg", "image/png"}
_ALLOWED_EXTENSIONS = {".jpg", ".jpeg", ".png"}


def _extract_original_filename(ruta_almacenamiento: str) -> str:
    basename = ruta_almacenamiento.split("/")[-1]
    return _UUID_PREFIX_RE.sub("", basename, count=1)


def _validate_image_upload(file: UploadFile, file_bytes: bytes) -> tuple[str, str, str]:
    if file.filename is None or not file.filename.strip():
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Falta el nombre del archivo.",
        )

    original_name = Path(file.filename).name
    extension = Path(original_name).suffix.lower()
    if extension not in _ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Formato de archivo no admitido. Solo se permiten imágenes JPG, JPEG o PNG.",
        )

    if file.content_type not in _ALLOWED_CONTENT_TYPES:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Tipo de contenido no admitido. Solo se permiten imágenes JPG o PNG.",
        )

    if not file_bytes:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="El archivo de imagen está vacío.",
        )

    try:
        with Image.open(io.BytesIO(file_bytes)) as pil_img:
            detected_format = (pil_img.format or "").upper()
            pil_img.verify()
    except (UnidentifiedImageError, OSError, ValueError) as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="El archivo no corresponde a una imagen JPG o PNG válida.",
        ) from exc

    if detected_format not in {"JPEG", "PNG"}:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Formato de imagen no admitido. Solo se permiten JPG o PNG.",
        )

    expected_content_type = "image/png" if detected_format == "PNG" else "image/jpeg"
    if file.content_type != expected_content_type:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="El tipo de contenido no coincide con el formato real de la imagen.",
        )

    formato = "PNG" if detected_format == "PNG" else "JPG"
    return original_name, formato, expected_content_type


def _build_image_response(
    img: ImagenIntraoralORM,
    storage: NeonImageStorage,
) -> ImagenResponse:
    try:
        url, url_expires_at = storage.create_read_url(img.ruta_almacenamiento)
    except ImageStorageError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="No fue posible generar la URL firmada de la imagen.",
        ) from exc

    return ImagenResponse(
        id=img.id,
        tipo_vista=img.tipo_vista,
        formato=img.formato,
        nombre_archivo=_extract_original_filename(img.ruta_almacenamiento),
        hash_sha256=img.hash_sha256,
        calidad_suficiente=img.calidad_suficiente,
        created_at=img.created_at,
        url=url,
        url_expires_at=url_expires_at,
    )


@router.get(
    "/",
    response_model=list[EstudioListItemResponse],
    summary="Listar estudios fotográficos intraorales",
)
def listar_estudios(
    db: DBSession,
    paciente_id: UUID | None = None,
    estado: str | None = None,
):
    """
    Lista el repositorio de estudios fotográficos para el flujo clínico del odontólogo.
    """

    query = db.query(EstudioORM).join(PacienteORM, EstudioORM.paciente_id == PacienteORM.id)
    if paciente_id:
        query = query.filter(EstudioORM.paciente_id == paciente_id)
    if estado:
        query = query.filter(EstudioORM.estado_procesamiento == estado)

    rows = query.order_by(EstudioORM.created_at.desc()).all()

    items = []
    for row in rows:
        diagnostico_id = row.diagnosticos[0].id if row.diagnosticos else None
        items.append(
            EstudioListItemResponse(
                id=row.id,
                paciente_id=row.paciente_id,
                paciente_nombre=f"{row.paciente.nombres} {row.paciente.apellidos}" if row.paciente else None,
                paciente_dni=row.paciente.dni if row.paciente else None,
                tipo_examen=row.tipo_examen,
                estado_procesamiento=row.estado_procesamiento,
                total_imagenes=len(row.imagenes),
                diagnostico_id=diagnostico_id,
                created_at=row.created_at,
            )
        )
    return items


@router.post(
    "/",
    response_model=dict,
    status_code=status.HTTP_201_CREATED,
    summary="Crear estudio imagenológico",
)
def crear_estudio(
    body: EstudioCreate,
    db: DBSession,
    estudio_repo: SQLAlchemyEstudioRepository = Depends(get_estudio_repository),
    paciente_repo: SQLAlchemyPacienteRepository = Depends(get_paciente_repository),
):
    """
    Crea un nuevo estudio imagenológico para un paciente.
    """
    try:
        handler = CargarEstudioHandler(estudio_repo, paciente_repo)
        estudio_id = handler.handle(
            CargarEstudioCommand(
                paciente_id=body.paciente_id,
                tipo_examen=body.tipo_examen,
                region_examinada=body.region_examinada,
                observaciones=body.observaciones,
            )
        )
        db.commit()
        return {"id": str(estudio_id)}
    except DomainException as e:
        db.rollback()
        logger.warning("No se pudo crear estudio: %s", e)
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=humanize_domain_error(e),
        ) from e


@router.get(
    "/{estudio_id}",
    response_model=EstudioResponse,
    summary="Obtener estudio por ID con fotografías",
)
def obtener_estudio(
    estudio_id: UUID,
    db: DBSession,
    storage: NeonImageStorage = Depends(get_image_storage),
):
    """
    Obtiene un estudio por su ID, incluyendo sus imágenes intraorales asociadas.
    """
    estudio = db.query(EstudioORM).filter(EstudioORM.id == estudio_id).first()
    if estudio is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No se encontró el estudio fotográfico solicitado.",
        )
    return EstudioResponse(
        id=estudio.id,
        paciente_id=estudio.paciente_id,
        tipo_examen=estudio.tipo_examen,
        estado_procesamiento=estudio.estado_procesamiento,
        imagenes=[_build_image_response(img, storage) for img in estudio.imagenes],
        created_at=estudio.created_at,
    )


@router.post(
    "/{estudio_id}/imagenes",
    response_model=ImagenResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Agregar imagen a un estudio",
)
def agregar_imagen(
    estudio_id: UUID,
    db: DBSession,
    repo: SQLAlchemyEstudioRepository = Depends(get_estudio_repository),
    storage: NeonImageStorage = Depends(get_image_storage),
    file: UploadFile = File(..., description="Archivo de imagen JPG/PNG"),
    tipo_vista: str = Form(...),
    calidad_suficiente: bool = Form(...),
    nitidez: float | None = Form(default=None),
    iluminacion: float | None = Form(default=None),
):
    """
    Guarda una imagen intraoral en almacenamiento privado y devuelve la URL firmada.
    """
    try:
        payload = ImagenCreate(
            tipo_vista=tipo_vista,
            calidad_suficiente=calidad_suficiente,
            nitidez=nitidez,
            iluminacion=iluminacion,
        )
    except ValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Los metadatos de la imagen clínica no son válidos.",
        ) from exc

    file_bytes = file.file.read()
    original_name, formato, content_type = _validate_image_upload(file, file_bytes)
    digest = hashlib.sha256(file_bytes).hexdigest()

    object_key = f"estudios/{estudio_id}/{uuid4()}_{original_name}"
    uploaded = False
    try:
        storage.upload(object_key, file_bytes, content_type)
        uploaded = True
        url, url_expires_at = storage.create_read_url(object_key)
    except ImageStorageError as exc:
        if uploaded:
            try:
                storage.delete(object_key)
            except ImageStorageError:
                logger.warning("No se pudo eliminar objeto huérfano '%s' tras error de URL firmada.", object_key)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="No fue posible guardar la imagen en almacenamiento privado.",
        ) from exc

    try:
        handler = AgregarImagenHandler(repo)
        imagen_id = handler.handle(
            AgregarImagenCommand(
                estudio_id=estudio_id,
                tipo_vista=payload.tipo_vista,
                formato=formato,
                ruta_almacenamiento=object_key,
                nombre_archivo=original_name,
                hash_sha256=digest,
                calidad_suficiente=payload.calidad_suficiente,
                nitidez=payload.nitidez,
                iluminacion=payload.iluminacion,
            )
        )
        db.commit()
    except DomainException as e:
        db.rollback()
        logger.warning("No se pudo agregar imagen al estudio %s: %s", estudio_id, e)
        try:
            storage.delete(object_key)
        except ImageStorageError:
            logger.warning("No se pudo eliminar objeto huérfano '%s' tras conflicto de dominio.", object_key)
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=humanize_domain_error(e),
        ) from e
    except Exception:
        db.rollback()
        try:
            storage.delete(object_key)
        except ImageStorageError:
            logger.warning("No se pudo eliminar objeto huérfano '%s' tras error de persistencia.", object_key)
        raise

    return ImagenResponse(
        id=imagen_id,
        tipo_vista=payload.tipo_vista,
        formato=formato,
        nombre_archivo=original_name,
        hash_sha256=digest,
        calidad_suficiente=payload.calidad_suficiente,
        created_at=datetime.now(timezone.utc),
        url=url,
        url_expires_at=url_expires_at,
    )


@router.post(
    "/{estudio_id}/analisis",
    response_model=dict,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Solicitar análisis IA / CDSS",
)
def solicitar_analisis(
    estudio_id: UUID,
    db: DBSession,
    background_tasks: BackgroundTasks,
    body: SolicitarAnalisisRequest | None = None,
    estudio_repo: SQLAlchemyEstudioRepository = Depends(get_estudio_repository),
    inferencia_repo: SQLAlchemyInferenciaRepository = Depends(get_inferencia_repository),
    modelo_repo: SQLAlchemyModeloMLRepository = Depends(get_modelo_repository),
):
    """
    Solicita análisis CDSS sobre un estudio fotográfico intraoral.
    Si no se envía modelo_ml_id, el CDSS selecciona automáticamente el
    modelo detector oficial aprobado para producción (YOLOv8n / best.pt).
    """
    try:
        modelo_id = body.modelo_ml_id if (body and body.modelo_ml_id) else None
        if not modelo_id:
            aprobado = modelo_repo.get_aprobado_produccion("YOLO")
            if aprobado:
                modelo_id = aprobado.modelo_ml_id
            else:
                primer = db.query(ModeloMLORM).filter(ModeloMLORM.aprobado_produccion == True).first()
                if not primer:
                    primer = db.query(ModeloMLORM).first()
                if primer:
                    modelo_id = primer.id
                else:
                    raise HTTPException(
                        status_code=status.HTTP_409_CONFLICT,
                        detail="No hay ningún modelo CDSS disponible en el sistema.",
                    )

        handler = SolicitarAnalisisIAHandler(estudio_repo, inferencia_repo)
        inferencia_id = handler.handle(
            SolicitarAnalisisIACommand(
                estudio_id=estudio_id,
                modelo_ml_id=modelo_id,
            )
        )
        db.commit()
        background_tasks.add_task(ejecutar_inferencia, inferencia_id)
        return {"inferencia_id": str(inferencia_id), "modelo_ml_id": str(modelo_id)}
    except DomainException as e:
        db.rollback()
        logger.warning("No se pudo iniciar análisis para estudio %s: %s", estudio_id, e)
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=humanize_domain_error(e),
        ) from e
