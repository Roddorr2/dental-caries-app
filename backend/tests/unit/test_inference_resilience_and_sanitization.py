"""
test_inference_resilience_and_sanitization.py
=============================================
Pruebas unitarias para:
1. Resolución resiliente de rutas del modelo detector (`resolve_model_path`).
2. Sanitización estricta de `error_mensaje` y `worker_id` (sin leaks de paths,
   `.env`, `MODEL_PATH`, `YOLO` ni hostnames/IDs de infraestructura).
3. Liberación de estudios (`EN_ANALISIS` -> `PENDIENTE` / `PROCESADO`) cuando
   una inferencia falla, evitando bloqueos permanentes.
"""

from datetime import datetime, timezone
import os
from pathlib import Path
from unittest.mock import MagicMock
from uuid import uuid4

import pytest

os.environ.setdefault("DATABASE_URL", "postgresql+psycopg2://user:pass@localhost:5432/test_db")
os.environ.setdefault("SECRET_KEY", "unit-test-secret-key")
os.environ.setdefault("MODEL_PATH", "ml/models/best.pt")

from app.api.routes.inferencias import obtener_inferencia  # noqa: E402
from app.application.services.analisis_service import ServicioAnalisisImagenologico  # noqa: E402
from app.core.security.inference_sanitizer import (  # noqa: E402
    GENERIC_INFERENCE_FAILURE_MESSAGE,
    NO_FINDINGS_MESSAGE,
    SERVICE_UNAVAILABLE_MESSAGE,
    STORAGE_UNAVAILABLE_MESSAGE,
    build_worker_id,
    classify_inference_exception,
    sanitize_public_error_message,
    sanitize_worker_id,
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
    InferenciaId,
    WorkerId,
)
from app.infrastructure.ml import yolo_detector  # noqa: E402
from app.infrastructure.storage.neon_image_storage import ImageStorageError  # noqa: E402


def _build_estudio_en_analisis() -> EstudioImagenologico:
    estudio = EstudioImagenologico.crear(
        paciente_id=uuid4(),
        tipo_examen=TipoExamen("OCLUSAL_MANDIBULAR"),
    )
    estudio.agregar_imagen(
        ImagenIntraoral(
            id=uuid4(),
            estudio_id=estudio.id,
            tipo_vista=TipoVista("OCLUSAL_MANDIBULAR"),
            ruta_almacenamiento=RutaAlmacenamiento("estudios/test/foto.jpg"),
            nombre_archivo="foto.jpg",
            formato=FormatoImagen("jpg"),
            calidad=CalidadImagen(suficiente=True, nitidez=0.9, iluminacion=0.9),
            hash_sha256=HashSHA256("a" * 64),
        )
    )
    estudio.iniciar_analisis()
    return estudio


def test_resolve_model_path_falls_back_from_stale_db_path_to_settings_model_path(
    monkeypatch, tmp_path: Path
):
    real_weights = tmp_path / "best.pt"
    real_weights.write_bytes(b"fake-weights")

    monkeypatch.setattr(yolo_detector.settings, "MODEL_PATH", str(real_weights))
    resolved = yolo_detector.resolve_model_path("/stale/path/from/dev/best.pt")
    assert resolved == real_weights.resolve()


def test_resolve_model_path_raises_for_missing_custom_model_without_silent_substitution(
    tmp_path: Path,
):
    missing_custom = tmp_path / "custom_nonexistent_model.pt"
    with pytest.raises(FileNotFoundError):
        yolo_detector.resolve_model_path(str(missing_custom))


def test_classify_inference_exception_never_leaks_internal_details():
    file_err = FileNotFoundError(
        "Modelo YOLO no encontrado en '../ml/models/best.pt'. Verifica MODEL_PATH en tu archivo .env."
    )
    msg_file = classify_inference_exception(file_err)
    assert msg_file == SERVICE_UNAVAILABLE_MESSAGE
    for forbidden in ("YOLO", "best.pt", "MODEL_PATH", ".env", "../ml"):
        assert forbidden not in msg_file

    storage_err = ImageStorageError("S3 bucket https://internal.s3.neon.tech failed")
    msg_storage = classify_inference_exception(storage_err)
    assert msg_storage == STORAGE_UNAVAILABLE_MESSAGE
    assert "neon.tech" not in msg_storage

    generic_err = RuntimeError("Traceback: psycopg2.OperationalError at /app/db.py")
    msg_generic = classify_inference_exception(generic_err)
    assert msg_generic == GENERIC_INFERENCE_FAILURE_MESSAGE
    assert "psycopg2" not in msg_generic


def test_sanitize_public_error_message_scrubs_legacy_leaked_db_rows():
    leaked = (
        "Modelo YOLO no encontrado en '../ml/models/best.pt'. "
        "Verifica MODEL_PATH en tu archivo .env."
    )
    sanitized = sanitize_public_error_message(leaked)
    assert sanitized == GENERIC_INFERENCE_FAILURE_MESSAGE
    assert "MODEL_PATH" not in sanitized
    assert ".env" not in sanitized
    assert "best.pt" not in sanitized

    assert sanitize_public_error_message(NO_FINDINGS_MESSAGE) == NO_FINDINGS_MESSAGE
    assert sanitize_public_error_message(None) is None


def test_worker_id_sanitization_masks_cloud_hostnames_deterministically():
    render_hostname = "srv-dbne03jrjlhs738hsr10-hibernate-8577db6f96-bls47"
    sanitized = sanitize_worker_id(render_hostname)
    assert sanitized is not None
    assert sanitized.startswith("cdss-worker-")
    assert "srv-" not in sanitized
    assert "hibernate" not in sanitized
    assert sanitize_worker_id(sanitized) == sanitized
    assert build_worker_id(render_hostname) == sanitized


def test_obtener_inferencia_endpoint_sanitizes_legacy_record():
    legacy_inf = InferenciaIA(
        id=uuid4(),
        estudio_id=uuid4(),
        modelo_ml_id=uuid4(),
        estado=EstadoInferencia("FALLIDO"),
        worker_id=WorkerId("srv-dbne03jrjlhs738hsr10-hibernate-8577db6f96-bls47"),
        error_mensaje=(
            "Modelo YOLO no encontrado en '../ml/models/best.pt'. "
            "Verifica MODEL_PATH en tu archivo .env."
        ),
        created_at=datetime.now(timezone.utc),
        completed_at=datetime.now(timezone.utc),
    )
    repo = MagicMock()
    repo.get_by_id.return_value = legacy_inf

    response = obtener_inferencia(inferencia_id=legacy_inf.id, repo=repo)

    assert response.estado == "FALLIDO"
    assert response.worker_id is not None
    assert response.worker_id.startswith("cdss-worker-")
    assert "srv-dbne" not in response.worker_id
    assert response.error_mensaje == GENERIC_INFERENCE_FAILURE_MESSAGE
    assert "MODEL_PATH" not in response.error_mensaje
    assert "best.pt" not in response.error_mensaje


def test_registrar_fallo_reverts_estudio_from_en_analisis_to_pendiente():
    estudio = _build_estudio_en_analisis()
    inferencia = InferenciaIA.crear(estudio_id=estudio.id, modelo_ml_id=uuid4())
    inferencia.iniciar(WorkerId(build_worker_id("test-host")))

    estudio_repo = MagicMock()
    estudio_repo.get_by_id.return_value = estudio
    inferencia_repo = MagicMock()
    inferencia_repo.get_by_id.return_value = inferencia
    diagnostico_repo = MagicMock()
    diagnostico_repo.get_by_estudio_id.return_value = []
    modelo_repo = MagicMock()

    servicio = ServicioAnalisisImagenologico(
        estudio_repo=estudio_repo,
        inferencia_repo=inferencia_repo,
        diagnostico_repo=diagnostico_repo,
        modelo_repo=modelo_repo,
    )

    servicio.registrar_fallo(
        inferencia_id=InferenciaId(inferencia.id),
        error_mensaje=SERVICE_UNAVAILABLE_MESSAGE,
    )

    assert inferencia.estado.es_fallido() is True
    assert estudio.estado_procesamiento.es_pendiente() is True
    assert estudio.puede_ser_analizado() is True
    estudio_repo.save.assert_called_once_with(estudio)


def test_registrar_fallo_restores_estudio_to_procesado_if_prior_diagnosis_exists():
    estudio = _build_estudio_en_analisis()
    inferencia = InferenciaIA.crear(estudio_id=estudio.id, modelo_ml_id=uuid4())
    inferencia.iniciar(WorkerId(build_worker_id("test-host")))

    estudio_repo = MagicMock()
    estudio_repo.get_by_id.return_value = estudio
    inferencia_repo = MagicMock()
    inferencia_repo.get_by_id.return_value = inferencia
    diagnostico_repo = MagicMock()
    diagnostico_repo.get_by_estudio_id.return_value = [object()]
    modelo_repo = MagicMock()

    servicio = ServicioAnalisisImagenologico(
        estudio_repo=estudio_repo,
        inferencia_repo=inferencia_repo,
        diagnostico_repo=diagnostico_repo,
        modelo_repo=modelo_repo,
    )

    servicio.registrar_fallo(
        inferencia_id=InferenciaId(inferencia.id),
        error_mensaje=GENERIC_INFERENCE_FAILURE_MESSAGE,
    )

    assert estudio.estado_procesamiento.es_procesado() is True
    assert estudio.puede_ser_analizado() is True
