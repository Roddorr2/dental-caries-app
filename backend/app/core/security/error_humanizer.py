"""
error_humanizer.py
==================
Capa centralizada de humanización de errores para la API HTTP.

Traduce excepciones internas de dominio (`DomainException`), validaciones
de Value Objects (`ValueError`) y errores de esquema FastAPI/Pydantic
(`RequestValidationError`) a mensajes clínicos claros en español natural.

Evita exponer al usuario final:
- Enums internos (`EN_ANALISIS`, `SUGERIDO_IA`, `PROCESADO`, etc.)
- UUIDs, hashes SHA-256, rutas, regex o estructuras `set(...)`
- Mensajes técnicos en inglés de Pydantic/Python
"""

from collections.abc import Sequence
from typing import Any

DEFAULT_DOMAIN_ERROR_MESSAGE = (
    "No se pudo completar la operación debido al estado actual del registro. "
    "Recarga la página e intenta nuevamente."
)
DEFAULT_VALIDATION_ERROR_MESSAGE = (
    "Algunos datos ingresados no son válidos. Revisa el formulario e intenta nuevamente."
)
DEFAULT_SERVER_ERROR_MESSAGE = (
    "Ocurrió un inconveniente inesperado en el servidor. Intenta nuevamente en unos momentos."
)

_FIELD_LABELS: dict[str, str] = {
    "dni": "DNI",
    "nombres": "nombres",
    "apellidos": "apellidos",
    "fecha_nacimiento": "fecha de nacimiento",
    "sexo": "sexo",
    "telefono": "teléfono",
    "email": "correo electrónico",
    "paciente_id": "paciente",
    "estudio_id": "estudio",
    "diagnostico_id": "diagnóstico",
    "inferencia_id": "análisis",
    "modelo_ml_id": "modelo de análisis",
    "odontologo_id": "odontólogo",
    "tipo_examen": "tipo de examen",
    "tipo_vista": "tipo de vista",
    "region_examinada": "región examinada",
    "observaciones": "observaciones",
    "calidad_suficiente": "calidad de la imagen",
    "nitidez": "nitidez",
    "iluminacion": "iluminación",
    "notas": "notas clínicas",
    "motivo": "motivo del rechazo",
    "file": "fotografía",
}


def humanize_domain_error(exc: BaseException | str) -> str:
    """
    Convierte una `DomainException` en un mensaje clínico comprensible
    para el odontólogo sin revelar estados internos ni UUIDs.
    """
    raw = str(exc).strip()
    lower = raw.lower()

    if "no puede iniciar análisis" in lower:
        if "en_analisis" in lower:
            return (
                "Este estudio ya está siendo analizado. "
                "Espera unos momentos a que finalice."
            )
        if "imágenes: 0" in lower or "imagenes: 0" in lower:
            return "Agrega al menos una fotografía intraoral antes de iniciar el análisis."
        return "No es posible iniciar el análisis de este estudio en su estado actual."

    if "agregar imágenes a un estudio en análisis" in lower:
        return "No puedes agregar fotografías mientras el estudio está siendo analizado."
    if "agregar imágenes a un estudio ya procesado" in lower:
        return (
            "Este estudio ya fue analizado y no admite nuevas fotografías. "
            "Crea un nuevo estudio si necesitas cargar más imágenes."
        )
    if "máximo de" in lower and "imágenes" in lower:
        return "Este estudio ya alcanzó el límite máximo de 10 fotografías."
    if "no tiene calidad suficiente" in lower:
        return (
            "La fotografía seleccionada no cumple con la calidad mínima "
            "requerida para el análisis clínico."
        )
    if "hash duplicado" in lower or "ya existe en el sistema" in lower:
        return (
            "Esta fotografía ya fue registrada anteriormente en el sistema. "
            "Selecciona una imagen diferente."
        )

    if "ya existe un paciente registrado con el dni" in lower:
        return "Ya existe un paciente registrado con ese número de DNI."
    if "ya se encuentra inactivo" in lower:
        return "El paciente ya se encuentra inactivo."
    if "está inactivo" in lower or "paciente inactivo" in lower:
        return (
            "El paciente seleccionado se encuentra inactivo "
            "y no puede realizar esta operación."
        )

    if "no existe el paciente" in lower:
        return "No se encontró el paciente seleccionado."
    if "no existe el estudio" in lower:
        return "No se encontró el estudio fotográfico solicitado."
    if "no existe el diagnóstico" in lower:
        return "No se encontró el diagnóstico solicitado."
    if "no existe el odontólogo" in lower:
        return "No se encontró el odontólogo seleccionado."
    if "no existe la inferencia" in lower:
        return "No se encontró el registro de análisis solicitado."
    if "no existe el modelo" in lower:
        return "El modelo de análisis seleccionado no está disponible."

    if "no está autorizado para validar" in lower:
        return (
            "El odontólogo seleccionado no cuenta con autorización "
            "para validar o rechazar diagnósticos."
        )
    if "no puede validarse" in lower:
        return "Este diagnóstico ya fue cerrado y no puede volver a validarse."
    if "no puede rechazarse" in lower:
        return "Este diagnóstico ya fue cerrado y no puede rechazarse."
    if "notas de validación no pueden estar vacías" in lower:
        return "Ingresa tus notas clínicas antes de validar el diagnóstico."
    if "motivo de rechazo no puede estar vacío" in lower:
        return "Indica el motivo clínico antes de rechazar el diagnóstico."
    if "iniciar revisión" in lower:
        return "Este diagnóstico ya no está disponible para iniciar revisión."
    if "no está aprobado para producción" in lower:
        return "El modelo de análisis seleccionado no está habilitado para uso clínico."
    if "sin hallazgos" in lower:
        return "No se detectaron hallazgos clínicos en las fotografías del estudio."

    return DEFAULT_DOMAIN_ERROR_MESSAGE


def humanize_value_error(exc: BaseException | str) -> str:
    """
    Convierte un `ValueError` de dominio/VOs en un mensaje amigable en español.
    """
    lower = str(exc).strip().lower()

    if "dni" in lower:
        return "El DNI debe contener exactamente 8 dígitos numéricos."
    if "nombres" in lower or "apellidos" in lower:
        return "Ingresa los nombres y apellidos completos del paciente."
    if "sexo" in lower:
        return "Selecciona un sexo válido (Masculino, Femenino u Otro)."
    if "teléfono" in lower or "telefono" in lower:
        return "Ingresa un número de teléfono de contacto válido."
    if "correo" in lower or "email" in lower:
        return "Ingresa un correo electrónico válido."
    if "tipo de examen" in lower:
        return "Selecciona un tipo de examen fotográfico válido."
    if "tipo de vista" in lower:
        return "Selecciona una vista fotográfica intraoral válida."
    if "formato inválido" in lower:
        return "Formato de imagen no admitido. Solo se permiten fotografías JPG o PNG."
    if "nitidez" in lower or "iluminación" in lower or "iluminacion" in lower:
        return "Los indicadores de calidad de la fotografía no son válidos."

    return DEFAULT_VALIDATION_ERROR_MESSAGE


def _extract_field_key(loc: Any) -> str | None:
    if not isinstance(loc, (list, tuple)) or not loc:
        return None
    for part in reversed(loc):
        if isinstance(part, str) and part not in {"body", "query", "path", "header"}:
            return part
    return None


def _humanize_single_pydantic_error(err: dict[str, Any]) -> str:
    field_key = _extract_field_key(err.get("loc"))
    label = _FIELD_LABELS.get(field_key or "", None)
    err_type = str(err.get("type", ""))

    if err_type == "missing":
        if label:
            return f"Completa el campo {label}."
        return "Faltan datos obligatorios en el formulario."

    if field_key == "dni":
        return "El DNI debe tener exactamente 8 dígitos numéricos."
    if field_key == "email":
        return "Ingresa un correo electrónico válido."
    if field_key == "sexo":
        return "Selecciona un sexo válido (Masculino, Femenino u Otro)."
    if field_key == "tipo_examen":
        return "Selecciona un tipo de examen fotográfico válido."
    if field_key == "tipo_vista":
        return "Selecciona una vista fotográfica intraoral válida."
    if field_key == "notas":
        return "Ingresa las notas clínicas de validación."
    if field_key == "motivo":
        return "Indica el motivo del rechazo."

    if "date" in err_type:
        if label:
            return f"Ingresa una fecha válida en {label}."
        return "Ingresa una fecha válida."

    if "uuid" in err_type:
        if label:
            return f"El identificador proporcionado para {label} no es válido."
        return "El identificador proporcionado no es válido."

    if label:
        return f"El valor ingresado en {label} no es válido."

    return DEFAULT_VALIDATION_ERROR_MESSAGE


def humanize_validation_errors(errors: Sequence[dict[str, Any]]) -> str:
    """
    Traduce la lista de errores de Pydantic/FastAPI (`RequestValidationError`)
    a una sola frase clara en español para mostrar al usuario clínico.
    """
    messages: list[str] = []
    for err in errors:
        if not isinstance(err, dict):
            continue
        msg = _humanize_single_pydantic_error(err)
        if msg not in messages:
            messages.append(msg)

    if not messages:
        return DEFAULT_VALIDATION_ERROR_MESSAGE

    return " ".join(messages[:3])
