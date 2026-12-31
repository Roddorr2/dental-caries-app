"""
inference_sanitizer.py
======================
Sanitización de mensajes de error y metadatos operativos del pipeline de
inferencia IA antes de persistir o exponerlos por la API HTTP.

Garantiza que nunca se filtren rutas del sistema de archivos, nombres de
variables de entorno (`.env`, `MODEL_PATH`), detalles de frameworks internos
ni hostnames/IDs de infraestructura cloud (p. ej. Render `srv-...`).
"""

import hashlib
import re
import socket

from app.infrastructure.storage.neon_image_storage import ImageStorageError

NO_FINDINGS_MESSAGE = (
    "El modelo no detectó ninguna patología en las imágenes del estudio."
)
STORAGE_UNAVAILABLE_MESSAGE = (
    "No fue posible acceder a las fotografías del estudio para completar el análisis. "
    "Intenta nuevamente."
)
SERVICE_UNAVAILABLE_MESSAGE = (
    "El servicio de análisis asistido por IA no está disponible temporalmente. "
    "Intenta nuevamente en unos momentos."
)
GENERIC_INFERENCE_FAILURE_MESSAGE = (
    "No se pudo completar el análisis del estudio por un error interno del servicio. "
    "Intenta nuevamente más tarde."
)

SAFE_PUBLIC_INFERENCE_MESSAGES: frozenset[str] = frozenset(
    {
        NO_FINDINGS_MESSAGE,
        STORAGE_UNAVAILABLE_MESSAGE,
        SERVICE_UNAVAILABLE_MESSAGE,
        GENERIC_INFERENCE_FAILURE_MESSAGE,
    }
)

_SANITIZED_WORKER_ID_RE = re.compile(r"^cdss-worker-[0-9a-f]{8}$")


def build_worker_id(hostname: str | None = None) -> str:
    """
    Genera un identificador opaco y determinista para el nodo de inferencia,
    sin exponer hostnames reales ni identificadores internos de cloud/pods.
    """
    raw = (hostname or socket.gethostname() or "default").strip()
    digest = hashlib.sha256(raw.encode("utf-8")).hexdigest()[:8]
    return f"cdss-worker-{digest}"


def sanitize_worker_id(raw_worker_id: str | None) -> str | None:
    """
    Garantiza que cualquier `worker_id` devuelto por la API (incluidos
    registros históricos en BD) sea un identificador opaco seguro.
    """
    if not raw_worker_id or not raw_worker_id.strip():
        return None
    normalized = raw_worker_id.strip()
    if _SANITIZED_WORKER_ID_RE.match(normalized):
        return normalized
    return build_worker_id(normalized)


def classify_inference_exception(exc: BaseException) -> str:
    """
    Traduce una excepción interna del worker a un mensaje clínico seguro
    para el usuario final. Los detalles técnicos quedan únicamente en logs.
    """
    if isinstance(exc, ImageStorageError):
        return STORAGE_UNAVAILABLE_MESSAGE
    if isinstance(exc, FileNotFoundError):
        return SERVICE_UNAVAILABLE_MESSAGE
    return GENERIC_INFERENCE_FAILURE_MESSAGE


def sanitize_public_error_message(raw_message: str | None) -> str | None:
    """
    Aplica defensa en profundidad al serializar `error_mensaje` en la API:
    solo permite mensajes de la lista blanca segura; cualquier texto técnico
    heredado en base de datos se reemplaza por un mensaje genérico seguro.
    """
    if raw_message is None:
        return None
    normalized = raw_message.strip()
    if not normalized:
        return None
    if normalized in SAFE_PUBLIC_INFERENCE_MESSAGES:
        return normalized
    return GENERIC_INFERENCE_FAILURE_MESSAGE
