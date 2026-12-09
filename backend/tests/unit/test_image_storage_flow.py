"""
test_image_storage_flow.py
==========================
Pruebas unitarias para el flujo de validación de imágenes, almacenamiento privado
obligatorio (sin fallback silencioso), limpieza ante fallos y descarga desde storage.
"""

from datetime import datetime, timedelta, timezone
import io
import os
from types import SimpleNamespace
from unittest.mock import MagicMock
from uuid import uuid4

from fastapi import HTTPException, UploadFile
from PIL import Image
import pytest
from starlette.datastructures import Headers

# Defaults seguros para entornos sin .env (p. ej. GitHub Actions)
os.environ.setdefault("DATABASE_URL", "postgresql+psycopg2://user:pass@localhost:5432/test_db")
os.environ.setdefault("SECRET_KEY", "unit-test-secret-key")
os.environ.setdefault("MODEL_PATH", "ml/models/best.pt")

from app.api.routes.estudios import (  # noqa: E402
    _build_image_response,
    _extract_original_filename,
    _validate_image_upload,
    agregar_imagen,
)
from app.core.config.dependencies import get_image_storage  # noqa: E402
from app.domain.shared.domain_exception import DomainException  # noqa: E402
from app.infrastructure.storage.neon_image_storage import ImageStorageError  # noqa: E402


def _make_image_bytes(fmt: str = "PNG") -> bytes:
    buf = io.BytesIO()
    img = Image.new("RGB", (16, 16), color=(220, 200, 180))
    img.save(buf, format=fmt)
    return buf.getvalue()


def _make_upload(filename: str, content: bytes, content_type: str) -> UploadFile:
    return UploadFile(
        file=io.BytesIO(content),
        filename=filename,
        headers=Headers({"content-type": content_type}),
    )


def test_extract_original_filename_strips_uuid_prefix():
    uid = uuid4()
    assert _extract_original_filename(f"estudios/abc/{uid}_molar_1.png") == "molar_1.png"
    assert _extract_original_filename("estudios/abc/foto_simple.jpg") == "foto_simple.jpg"


def test_validate_image_upload_accepts_real_png_and_jpeg():
    png_bytes = _make_image_bytes("PNG")
    name, fmt, content_type = _validate_image_upload(
        _make_upload("occlusal.png", png_bytes, "image/png"),
        png_bytes,
    )
    assert (name, fmt, content_type) == ("occlusal.png", "PNG", "image/png")

    jpg_bytes = _make_image_bytes("JPEG")
    name, fmt, content_type = _validate_image_upload(
        _make_upload("molar.jpeg", jpg_bytes, "image/jpeg"),
        jpg_bytes,
    )
    assert (name, fmt, content_type) == ("molar.jpeg", "JPG", "image/jpeg")


@pytest.mark.parametrize(
    "filename,content,content_type",
    [
        ("scan.dcm", b"not-a-dicom", "application/dicom"),
        ("photo.webp", _make_image_bytes("PNG"), "image/png"),
        ("photo.png", b"corrupted-bytes", "image/png"),
        ("empty.jpg", b"", "image/jpeg"),
        ("mismatch.jpg", _make_image_bytes("PNG"), "image/jpeg"),
        ("mismatch.png", _make_image_bytes("JPEG"), "image/png"),
    ],
)
def test_validate_image_upload_rejects_invalid_files_with_422(filename, content, content_type):
    upload = _make_upload(filename, content, content_type)
    with pytest.raises(HTTPException) as exc_info:
        _validate_image_upload(upload, content)
    assert exc_info.value.status_code == 422


def test_get_image_storage_fails_explicitly_without_env_vars(monkeypatch):
    for var in (
        "AWS_ENDPOINT_URL_S3",
        "AWS_REGION",
        "AWS_ACCESS_KEY_ID",
        "AWS_SECRET_ACCESS_KEY",
    ):
        monkeypatch.delenv(var, raising=False)

    with pytest.raises(HTTPException) as exc_info:
        get_image_storage()
    assert exc_info.value.status_code == 503


def test_build_image_response_fails_explicitly_when_presign_fails():
    storage = MagicMock()
    storage.create_read_url.side_effect = ImageStorageError("presign error")
    img_orm = SimpleNamespace(
        id=uuid4(),
        tipo_vista="OCLUSAL_MANDIBULAR",
        formato="PNG",
        ruta_almacenamiento=f"estudios/{uuid4()}/{uuid4()}_foto.png",
        hash_sha256="a" * 64,
        calidad_suficiente=True,
        created_at=datetime.now(timezone.utc),
    )

    with pytest.raises(HTTPException) as exc_info:
        _build_image_response(img_orm, storage)
    assert exc_info.value.status_code == 503


def test_agregar_imagen_cleans_up_storage_on_domain_conflict(monkeypatch):
    estudio_id = uuid4()
    png_bytes = _make_image_bytes("PNG")
    upload = _make_upload("duplicada.png", png_bytes, "image/png")

    db = MagicMock()
    repo = MagicMock()
    storage = MagicMock()
    storage.create_read_url.return_value = (
        "https://storage.example/signed",
        datetime.now(timezone.utc) + timedelta(minutes=15),
    )

    class FailingHandler:
        def __init__(self, _repo):
            pass

        def handle(self, _cmd):
            raise DomainException("La imagen ya existe en el sistema (hash duplicado).")

    monkeypatch.setattr("app.api.routes.estudios.AgregarImagenHandler", FailingHandler)

    with pytest.raises(HTTPException) as exc_info:
        agregar_imagen(
            estudio_id=estudio_id,
            db=db,
            repo=repo,
            storage=storage,
            file=upload,
            tipo_vista="OCLUSAL_MANDIBULAR",
            calidad_suficiente=True,
            nitidez=0.9,
            iluminacion=0.85,
        )

    assert exc_info.value.status_code == 409
    db.rollback.assert_called_once()
    storage.upload.assert_called_once()
    uploaded_key = storage.upload.call_args.args[0]
    storage.delete.assert_called_once_with(uploaded_key)
