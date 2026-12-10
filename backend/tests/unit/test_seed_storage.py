"""
test_seed_storage.py
====================
Pruebas unitarias para los seeders (`seed_bootstrap.py` y `seed.py`):
- Verifica que las imágenes de muestra se suban a object storage con keys limpias (sin `/` inicial).
- Verifica que todos los estudios demo apunten únicamente a keys reales de object storage.
"""

import os
from pathlib import Path
from unittest.mock import MagicMock

import pytest

# Defaults seguros para entornos CI sin .env
os.environ.setdefault("DATABASE_URL", "postgresql+psycopg2://user:pass@localhost:5432/test_db")
os.environ.setdefault("SECRET_KEY", "unit-test-secret-key")
os.environ.setdefault("MODEL_PATH", "ml/models/best.pt")

from scripts.seed import (  # noqa: E402
    DEFAULT_SAMPLES_DIR,
    ESTUDIOS_SPECS,
    SAMPLE_IMAGE_KEYS,
    upload_sample_images_to_storage,
)
from scripts.seed_bootstrap import gen_uuid  # noqa: E402


def test_sample_keys_have_no_leading_slash():
    assert len(SAMPLE_IMAGE_KEYS) == 3
    for filename, object_key in SAMPLE_IMAGE_KEYS.items():
        assert not object_key.startswith("/")
        assert object_key == f"samples/{filename}"


def test_estudios_specs_reference_uploaded_storage_keys():
    valid_keys = set(SAMPLE_IMAGE_KEYS.values())
    for spec in ESTUDIOS_SPECS:
        if spec.get("img_vista"):
            ruta = spec["img_ruta"]
            assert not ruta.startswith("/"), f"Ruta con slash inicial no válida para S3: {ruta}"
            assert ruta in valid_keys


def test_upload_sample_images_to_storage_uploads_all_files():
    storage = MagicMock()
    uploaded = upload_sample_images_to_storage(storage, samples_dir=DEFAULT_SAMPLES_DIR)

    assert uploaded == SAMPLE_IMAGE_KEYS
    assert storage.upload.call_count == len(SAMPLE_IMAGE_KEYS)

    uploaded_keys = set()
    for call in storage.upload.call_args_list:
        key, content, content_type = call.args
        uploaded_keys.add(key)
        assert isinstance(content, bytes) and len(content) > 0
        assert content_type == "image/jpeg"

    assert uploaded_keys == set(SAMPLE_IMAGE_KEYS.values())


def test_upload_sample_images_raises_when_file_missing(tmp_path: Path):
    storage = MagicMock()
    with pytest.raises(FileNotFoundError):
        upload_sample_images_to_storage(storage, samples_dir=tmp_path)


def test_gen_uuid_is_deterministic():
    assert gen_uuid("odontologo", "48291") == gen_uuid("odontologo", "48291")
    assert gen_uuid("odontologo", "48291") != gen_uuid("odontologo", "39182")
