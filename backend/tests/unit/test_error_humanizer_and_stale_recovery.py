"""
test_error_humanizer_and_stale_recovery.py
==========================================
Pruebas unitarias para:
1. Humanización de errores de dominio (`DomainException`), Value Objects
   (`ValueError`) y validación de requests (`RequestValidationError`).
2. Configuración de `debug=Settings.DEBUG` y manejadores globales en FastAPI.
3. Recuperación automática de estudios atascados en `EN_ANALISIS` sin
   inferencia activa (o con inferencia huérfana expirada) al reintentar análisis.
"""

from datetime import datetime, timedelta, timezone
import os
from unittest.mock import MagicMock
from uuid import uuid4

from fastapi.testclient import TestClient
import pytest

os.environ.setdefault("DATABASE_URL", "postgresql+psycopg2://user:pass@localhost:5432/test_db")
os.environ.setdefault("SECRET_KEY", "unit-test-secret-key")
os.environ.setdefault("MODEL_PATH", "ml/models/best.pt")

from app.application.commands.solicitar_analisis import SolicitarAnalisisIACommand  # noqa: E402
from app.application.handlers.solicitar_analisis import SolicitarAnalisisIAHandler  # noqa: E402
from app.core.security.error_humanizer import (  # noqa: E402
    DEFAULT_DOMAIN_ERROR_MESSAGE,
    humanize_domain_error,
    humanize_validation_errors,
    humanize_value_error,
)
from app.domain.estudios.entites import EstudioImagenologico, ImagenIntraoral  # noqa: E402
from app.domain.estudios.value_objects import (  # noqa: E402
    CalidadImagen,
    FormatoImagen,
    HashSHA256,
    RutaAlmacenamiento,
    TipoExamen,
    TipoVista,
)
from app.domain.inferencias.entities import InferenciaIA  # noqa: E402
from app.domain.inferencias.value_objects import (  # noqa: E402
    EstadoInferencia,
    WorkerId,
)
from app.domain.shared.domain_exception import DomainException  # noqa: E402
from app.main import app  # noqa: E402


def _make_estudio_en_analisis() -> EstudioImagenologico:
    estudio = EstudioImagenologico.crear(
        paciente_id=uuid4(),
        tipo_examen=TipoExamen("LATERAL_DERECHA"),
    )
    estudio.agregar_imagen(
        ImagenIntraoral(
            id=uuid4(),
            estudio_id=estudio.id,
            tipo_vista=TipoVista("OCLUSAL_MANDIBULAR"),
            ruta_almacenamiento=RutaAlmacenamiento("estudios/test/maxilar.jpg"),
            nombre_archivo="maxilar.jpg",
            formato=FormatoImagen("jpg"),
            calidad=CalidadImagen(suficiente=True, nitidez=0.9, iluminacion=0.9),
            hash_sha256=HashSHA256("b" * 64),
        )
    )
    estudio.iniciar_analisis()
    return estudio


@pytest.mark.parametrize(
    "raw_domain_msg,forbidden_tokens",
    [
        (
            "El estudio no puede iniciar análisis. Estado: EN_ANALISIS, Imágenes: 1.",
            ("EN_ANALISIS", "Estado:", "Imágenes: 1"),
        ),
        (
            "La imagen 'foto.jpg' ya existe en el sistema (hash duplicado).",
            ("hash duplicado",),
        ),
        (
            "El diagnóstico no puede validarse desde el estado 'VALIDADO'.",
            ("VALIDADO",),
        ),
        (
            f"No existe el paciente con ID '{uuid4()}'.",
            ("ID", "-"),
        ),
        (
            "Error interno raro de dominio no mapeado XYZ_999",
            ("XYZ_999",),
        ),
    ],
)
def test_humanize_domain_error_hides_enums_uuids_and_technical_jargon(
    raw_domain_msg: str, forbidden_tokens: tuple[str, ...]
):
    human = humanize_domain_error(DomainException(raw_domain_msg))
    assert isinstance(human, str) and len(human) > 10
    for token in forbidden_tokens:
        assert token not in human


def test_humanize_domain_error_falls_back_cleanly():
    assert humanize_domain_error(DomainException("Estado raro interno")) == DEFAULT_DOMAIN_ERROR_MESSAGE


def test_humanize_value_error_hides_python_sets_and_raw_patterns():
    msg = humanize_value_error(ValueError("Sexo inválido: 'X'. Permitidos: {'M', 'F', 'OTRO'}"))
    assert "{" not in msg
    assert "Permitidos" not in msg
    assert "sexo" in msg.lower()


def test_humanize_validation_errors_translates_pydantic_to_spanish():
    pydantic_errors = [
        {"type": "string_pattern_mismatch", "loc": ("body", "dni"), "msg": "String should match pattern"},
        {"type": "value_error", "loc": ("body", "email"), "msg": "value is not a valid email address"},
    ]
    msg = humanize_validation_errors(pydantic_errors)
    assert "String should match" not in msg
    assert "value is not a valid" not in msg
    assert "DNI" in msg
    assert "correo electrónico" in msg


def test_fastapi_request_validation_handler_returns_spanish_string():
    client = TestClient(app)
    res = client.post(
        "/api/v1/pacientes/",
        json={
            "dni": "abc",
            "nombres": "",
            "apellidos": "Test",
            "fecha_nacimiento": "no-es-fecha",
            "sexo": "X",
            "telefono": "999",
            "email": "correo-malo",
        },
    )
    assert res.status_code == 422
    detail = res.json()["detail"]
    assert isinstance(detail, str)
    assert "String should match" not in detail
    assert "Input should" not in detail


def test_solicitar_analisis_auto_recovers_stale_en_analisis_when_previous_inference_failed():
    estudio = _make_estudio_en_analisis()
    modelo_id = uuid4()
    failed_inf = InferenciaIA(
        id=uuid4(),
        estudio_id=estudio.id,
        modelo_ml_id=modelo_id,
        estado=EstadoInferencia("FALLIDO"),
        created_at=datetime.now(timezone.utc) - timedelta(minutes=2),
        completed_at=datetime.now(timezone.utc) - timedelta(minutes=1),
        error_mensaje="Error previo",
    )

    estudio_repo = MagicMock()
    estudio_repo.get_by_id.return_value = estudio
    inferencia_repo = MagicMock()
    inferencia_repo.get_by_estudio_id.return_value = [failed_inf]

    handler = SolicitarAnalisisIAHandler(estudio_repo, inferencia_repo)
    new_inf_id = handler.handle(
        SolicitarAnalisisIACommand(estudio_id=estudio.id, modelo_ml_id=modelo_id)
    )

    assert new_inf_id is not None
    assert estudio.estado_procesamiento.es_en_analisis() is True
    estudio_repo.save.assert_called_once_with(estudio)
    inferencia_repo.save.assert_called_once()


def test_solicitar_analisis_still_blocks_when_recent_active_inference_exists():
    estudio = _make_estudio_en_analisis()
    modelo_id = uuid4()
    active_inf = InferenciaIA(
        id=uuid4(),
        estudio_id=estudio.id,
        modelo_ml_id=modelo_id,
        estado=EstadoInferencia("EN_PROCESO"),
        worker_id=WorkerId("cdss-worker-12345678"),
        created_at=datetime.now(timezone.utc) - timedelta(seconds=30),
    )

    estudio_repo = MagicMock()
    estudio_repo.get_by_id.return_value = estudio
    inferencia_repo = MagicMock()
    inferencia_repo.get_by_estudio_id.return_value = [active_inf]

    handler = SolicitarAnalisisIAHandler(estudio_repo, inferencia_repo)
    with pytest.raises(DomainException) as exc_info:
        handler.handle(
            SolicitarAnalisisIACommand(estudio_id=estudio.id, modelo_ml_id=modelo_id)
        )

    assert "EN_ANALISIS" in str(exc_info.value)
    human = humanize_domain_error(exc_info.value)
    assert "EN_ANALISIS" not in human
    assert "ya está siendo analizado" in human


def test_solicitar_analisis_recovers_orphaned_en_proceso_inference_after_timeout():
    estudio = _make_estudio_en_analisis()
    modelo_id = uuid4()
    orphaned_inf = InferenciaIA(
        id=uuid4(),
        estudio_id=estudio.id,
        modelo_ml_id=modelo_id,
        estado=EstadoInferencia("EN_PROCESO"),
        worker_id=WorkerId("cdss-worker-12345678"),
        created_at=datetime.now(timezone.utc) - timedelta(minutes=25),
    )

    estudio_repo = MagicMock()
    estudio_repo.get_by_id.return_value = estudio
    inferencia_repo = MagicMock()
    inferencia_repo.get_by_estudio_id.return_value = [orphaned_inf]

    handler = SolicitarAnalisisIAHandler(estudio_repo, inferencia_repo)
    new_inf_id = handler.handle(
        SolicitarAnalisisIACommand(estudio_id=estudio.id, modelo_ml_id=modelo_id)
    )

    assert new_inf_id is not None
    assert orphaned_inf.estado.es_fallido() is True
    assert inferencia_repo.save.call_count == 2
