"""
conftest.py (tests/integration)
===============================
Fixtures de integración reales:
- PostgreSQL controlada (nunca producción; aplica migraciones Alembic `upgrade head`).
- Almacenamiento S3 privado obligatorio (`NeonImageStorage`: Neon real o MinIO en CI).
- Bootstrap idempotente (`odontologos` + `modelos_ml`) sin datos ficticios.
- FastAPI `TestClient` real ejecutando el stack completo (routes, handlers, worker, event bus).
"""

import os
from pathlib import Path
from typing import Generator

from alembic import command
from alembic.config import Config as AlembicConfig
from botocore.exceptions import ClientError
from dotenv import load_dotenv
from fastapi.testclient import TestClient
import pytest
from sqlalchemy import text
from sqlalchemy.orm import Session

BACKEND_DIR = Path(__file__).resolve().parents[2]
REPO_ROOT = BACKEND_DIR.parent
DEFAULT_TEST_DATABASE_URL = (
    "postgresql+psycopg2://postgres:123456789@localhost:5432/dental_app_test"
)

# Cargar .env.test local si existe (sin sobreescribir variables ya inyectadas por CI/shell)
load_dotenv(REPO_ROOT / ".env.test", override=False)

# 1. Resolver BD de prueba ANTES de importar settings/connection/app
test_database_url = os.getenv("TEST_DATABASE_URL", DEFAULT_TEST_DATABASE_URL)
if "neon.tech" in test_database_url and os.getenv("ALLOW_REMOTE_TEST_DB") != "1":
    raise RuntimeError(
        "TEST_DATABASE_URL apunta a Neon remoto. Usa una BD PostgreSQL de prueba "
        "local/CI o define ALLOW_REMOTE_TEST_DB=1 explícitamente."
    )

os.environ["DATABASE_URL"] = test_database_url
os.environ.setdefault("SECRET_KEY", "integration-test-secret-key")
os.environ.setdefault("MODEL_PATH", str(REPO_ROOT / "ml" / "models" / "best.pt"))
os.environ.setdefault("DEBUG", "False")

# Cargar variables de storage desde backend/.env sin sobreescribir las ya fijadas (como DATABASE_URL)
load_dotenv(BACKEND_DIR / ".env", override=False)

from app.infrastructure.database.connection import SessionLocal, engine  # noqa: E402
from app.infrastructure.database.models.estudio_model import ImagenIntraoralORM  # noqa: E402
from app.infrastructure.storage.neon_image_storage import (  # noqa: E402
    ImageStorageError,
    NeonImageStorage,
)
from app.main import app  # noqa: E402
from scripts.seed_bootstrap import seed_modelos_ml, seed_odontologos  # noqa: E402

ALL_TABLES = [
    "auditoria_diagnosticos",
    "auditoria_estudios",
    "rm_cola_revision",
    "rm_estadisticas_modelo",
    "rm_historial_paciente",
    "hallazgos",
    "diagnosticos",
    "inferencias_ia",
    "imagenes_intraorales",
    "estudios_imagenologicos",
    "modelos_ml",
    "odontologos",
    "pacientes",
]


def _ensure_storage_ready() -> NeonImageStorage:
    """
    Exige Neon Object Storage / S3-compatible configurado (sin fallback).
    Si el endpoint es local (MinIO) y el bucket no existe, lo crea automáticamente.
    """
    try:
        storage = NeonImageStorage()
    except ImageStorageError as exc:
        pytest.fail(
            f"Almacenamiento S3 privado obligatorio no configurado para pruebas de integración: {exc}"
        )

    endpoint = os.getenv("AWS_ENDPOINT_URL_S3", "")
    try:
        storage.client.head_bucket(Bucket=storage.bucket)
    except ClientError as exc:
        error_code = str(exc.response.get("Error", {}).get("Code", ""))
        is_local_s3 = any(host in endpoint for host in ("localhost", "127.0.0.1", "minio"))
        if is_local_s3 and error_code in {"404", "NoSuchBucket", "NotFound"}:
            storage.client.create_bucket(Bucket=storage.bucket)
        else:
            pytest.fail(
                f"El bucket S3 '{storage.bucket}' en '{endpoint}' no es accesible: {exc}"
            )

    return storage


def _truncate_all_tables(db: Session) -> None:
    for table in ALL_TABLES:
        db.execute(text(f"TRUNCATE TABLE {table} CASCADE;"))
    db.commit()


@pytest.fixture(scope="session", autouse=True)
def migrated_test_database() -> Generator[None, None, None]:
    """Aplica todas las migraciones Alembic (`upgrade head`) sobre la BD de pruebas."""
    alembic_cfg = AlembicConfig(str(BACKEND_DIR / "alembic.ini"))
    alembic_cfg.set_main_option("script_location", str(BACKEND_DIR / "migrations"))
    alembic_cfg.set_main_option("sqlalchemy.url", test_database_url)
    command.upgrade(alembic_cfg, "head")
    yield
    engine.dispose()


@pytest.fixture(scope="session")
def image_storage() -> NeonImageStorage:
    """Valida la conectividad real al almacenamiento de objetos privado."""
    return _ensure_storage_ready()


@pytest.fixture()
def db_session(image_storage: NeonImageStorage) -> Generator[Session, None, None]:
    """
    Aísla cada prueba limpiando tablas + cargando el catálogo mínimo reproducible
    (`odontologos` y `modelos_ml`), y borra objetos subidos a S3 al finalizar.
    """
    db = SessionLocal()
    _truncate_all_tables(db)
    seed_odontologos(db)
    seed_modelos_ml(db, solo_produccion=True)

    try:
        yield db
    finally:
        # Limpiar objetos subidos durante el test para no dejar basura en Neon/MinIO
        try:
            db.rollback()
            rutas = [
                row[0]
                for row in db.query(ImagenIntraoralORM.ruta_almacenamiento).all()
            ]
            for key in rutas:
                try:
                    image_storage.delete(key)
                except ImageStorageError:
                    pass
        finally:
            _truncate_all_tables(db)
            db.close()


@pytest.fixture()
def api_client(db_session: Session) -> Generator[TestClient, None, None]:
    """Cliente FastAPI TestClient real con eventos de ciclo de vida habilitados."""
    with TestClient(app) as client:
        yield client
