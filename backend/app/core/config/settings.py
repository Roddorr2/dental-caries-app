"""
settings.py
===========
Variables de entorno del proyecto cargadas con Pydantic Settings.

Lee desde un archivo .env en la raíz del backend.
Falla explícitamente si faltan variables obligatorias.

Variables requeridas en .env:
    DATABASE_URL=postgresql+psycopg2://user:password@localhost:5432/dental_db
    SECRET_KEY=tu_clave_secreta_aqui
    MODEL_PATH=ml/models/best.pt

Variables opcionales (tienen defaults):
    DEBUG=False
    APP_NAME=Dental Diagnostic API
    API_V1_PREFIX=/api/v1
    ALLOWED_ORIGINS=http://localhost:3000
    MODEL_CONFIDENCE_THRESHOLD=0.25
    MAX_IMAGES_PER_STUDY=10
"""

from pathlib import Path

from dotenv import load_dotenv
from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import Field

_BACKEND_ENV_FILE = Path(__file__).resolve().parents[3] / ".env"
load_dotenv(_BACKEND_ENV_FILE, override=False)

class Settings(BaseSettings):

    model_config = SettingsConfigDict(
        env_file=str(_BACKEND_ENV_FILE),
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    APP_NAME: str = Field(default="Dental Diagnostic API")
    DEBUG: bool = Field(default=False)
    API_V1_PREFIX: str = Field(default="/api/v1")

    DATABASE_URL: str = Field(
        ...,
        description="PostgreSQL connection string. Ejemplo: postgresql=psycopg2://user:pass@localhost:5321/dental_db",
    )

    SECRET_KEY: str = Field(
        ...,
        description="Clave secreta para JWT y operaciones criptográficas",
    )

    MODEL_PATH: str = Field(
        ...,
        description="Ruta relativa al modelo YOLO entrenado. Ejemplo ml/models/best.pt",
    )

    MODEL_CONFIDENCE_THRESHOLD: float = Field(
        default=0.40,
        ge=0.0,
        le=1.0,
        description="Umbral mínimo de confianza para aceptar una detección.",
    )

    ALLOWED_ORIGINS: str = Field(
        default="http://localhost:5173,http://localhost:3000,http://127.0.0.1:5173",
        description="Orígenes permitidos para CORS, separados por comas",
    )
    
    @property
    def allowed_origins_list(self) -> list[str]:
        """Convierte la string de orígenes a lista para FastAPI CORSMiddleware"""
        origins = [
            origin.strip().rstrip("/")
            for origin in self.ALLOWED_ORIGINS.split(",")
            if origin.strip()
        ]
        if "*" in origins:
            raise ValueError(
                "ALLOWED_ORIGINS debe enumerar orígenes explícitos; "
                "no se permite '*' con credenciales habilitadas."
            )
        return origins

    MAX_IMAGES_PER_STUDY: int = Field(
        default=10,
        description="Máximo de imágenes permitidos por estudio imagenológico."
    )

    AWS_ENDPOINT_URL_S3: str | None = Field(
        default=None,
        description="Endpoint S3 privado (Neon Object Storage / MinIO).",
    )
    AWS_REGION: str | None = Field(
        default=None,
        description="Región S3 para firma de URLs.",
    )
    AWS_ACCESS_KEY_ID: str | None = Field(
        default=None,
        description="Access key para el bucket privado de imágenes.",
    )
    AWS_SECRET_ACCESS_KEY: str | None = Field(
        default=None,
        description="Secret key para el bucket privado de imágenes.",
    )
    IMAGE_STORAGE_BUCKET: str = Field(
        default="images",
        description="Nombre del bucket privado para imágenes clínicas.",
    )
    IMAGE_URL_TTL_SECONDS: int = Field(
        default=900,
        ge=60,
        description="Tiempo de expiración (segundos) de las URLs firmadas.",
    )

SettingsClass = Settings
settings = Settings()
Settings = settings
