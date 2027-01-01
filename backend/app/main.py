"""
main.py
=======
Entry point del backend — dental-app.

Sistema de Apoyo al Diagnóstico Odontológico con ML/DL.

Configura:
- Aplicación FastAPI con metadata
- CORS middleware
- Routers de la API
- Verificación de BD al startup
- Health check endpoint

Autor: Rodrigo
Versión: 1.0 — Abril 2026
"""

import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.routes import diagnosticos, estudios, inferencias, metricas, modelos, pacientes
from app.core.config.settings import Settings
from app.core.security.error_humanizer import (
    DEFAULT_SERVER_ERROR_MESSAGE,
    humanize_domain_error,
    humanize_validation_errors,
    humanize_value_error,
)
from app.domain.shared.domain_exception import DomainException

logging.basicConfig(
    level=logging.DEBUG if Settings.DEBUG else logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(name)s — %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger(__name__)

app = FastAPI(
    title="Dental App — Sistema de Apoyo al Diagnóstico Odontológico",
    description=(
        "API REST con ML/DL para detección de patologías dentales intraorales. "
        "Arquitectura DDD + CQRS. Modelos: YOLOv8n (producción), "
        "SVM/RF con HOG+LBP (comparación)."
    ),
    version="1.0.0",
    debug=Settings.DEBUG,
    docs_url="/docs",
    redoc_url="/redoc",
    contact={"name": "Rodrigo"},
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=Settings.allowed_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


app.include_router(pacientes.router,    prefix=Settings.API_V1_PREFIX)
app.include_router(estudios.router,     prefix=Settings.API_V1_PREFIX)
app.include_router(diagnosticos.router, prefix=Settings.API_V1_PREFIX)
app.include_router(inferencias.router,  prefix=Settings.API_V1_PREFIX)
app.include_router(modelos.router,      prefix=Settings.API_V1_PREFIX)
app.include_router(metricas.router,     prefix=Settings.API_V1_PREFIX)


@app.exception_handler(RequestValidationError)
async def request_validation_exception_handler(
    request: Request, exc: RequestValidationError
) -> JSONResponse:
    """Traduce errores de validación Pydantic/FastAPI a español clínico claro."""
    logger.warning(
        "Validación de request fallida en %s %s: %s",
        request.method,
        request.url.path,
        exc.errors(),
    )
    return JSONResponse(
        status_code=422,
        content={"detail": humanize_validation_errors(exc.errors())},
    )


@app.exception_handler(DomainException)
async def domain_exception_handler(
    request: Request, exc: DomainException
) -> JSONResponse:
    """Traduce cualquier DomainException no capturada en ruta a un 409 amigable."""
    logger.warning(
        "Regla de dominio rechazada en %s %s: %s",
        request.method,
        request.url.path,
        exc,
    )
    return JSONResponse(
        status_code=409,
        content={"detail": humanize_domain_error(exc)},
    )


@app.exception_handler(ValueError)
async def value_error_exception_handler(
    request: Request, exc: ValueError
) -> JSONResponse:
    """Traduce cualquier ValueError de dominio a un 422 amigable."""
    logger.warning(
        "Valor inválido en %s %s: %s",
        request.method,
        request.url.path,
        exc,
    )
    return JSONResponse(
        status_code=422,
        content={"detail": humanize_value_error(exc)},
    )


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    """Captura errores no controlados para evitar fugas de implementación en producción."""
    logger.error(
        "Error interno no controlado en %s %s: %s",
        request.method,
        request.url.path,
        exc,
        exc_info=True,
    )
    return JSONResponse(
        status_code=500,
        content={"detail": DEFAULT_SERVER_ERROR_MESSAGE},
    )


@app.on_event("startup")
def on_startup() -> None:
    """
    Ejecutado al arrancar el servidor.

    Verifica la conexión a PostgreSQL y registra
    las URLs disponibles en los logs.
    """
    logger.info("Arrancando dental-app backend v%s...", app.version)

    try:
        from sqlalchemy import text
        from app.infrastructure.database.connection import engine
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        logger.info("Conexión a PostgreSQL: OK")
    except Exception as e:
        logger.error("No se pudo conectar a PostgreSQL: %s", e)
        raise

    try:
        from app.infrastructure.ml.yolo_detector import resolve_model_path

        resolved_model = resolve_model_path()
        logger.info("Modelo detector ML verificado en: %s", resolved_model)
    except FileNotFoundError as exc:
        logger.error("Modelo detector ML no disponible al iniciar: %s", exc)

    logger.info(
        "Endpoints disponibles en: http://localhost:8000%s",
        Settings.API_V1_PREFIX,
    )
    logger.info("Documentación: http://localhost:8000/docs")


@app.on_event("shutdown")
def on_shutdown() -> None:
    """Ejecutado al apagar el servidor."""
    logger.info("Apagando dental-app backend...")


@app.get("/health", tags=["Health"])
@app.get(f"{Settings.API_V1_PREFIX}/estado", tags=["Health"])
def health_check() -> dict:
    """
    Verifica que el servidor está corriendo.

    Returns
    -------
    dict
        Estado del servidor y versión.
    """
    return {
        "status": "ok",
        "version": app.version,
    }