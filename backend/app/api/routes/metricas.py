"""
metricas.py
===========
Router FastAPI para observabilidad y métricas globales del sistema CDSS.

Endpoints:
    GET /metricas/sistema → métricas globales dinámicas (clínicas, validación, IA, auditoría)
"""

from fastapi import APIRouter

from app.api.schemas.modelo_schemas import MetricasSistemaResponse
from app.application.queries.metricas_sistema import ObtenerMetricasSistemaQuery
from app.application.services.diagnostico_service import ServicioDiagnostico
from app.core.config.dependencies import DBSession

router = APIRouter(prefix="/metricas", tags=["Métricas del Sistema"])


@router.get(
    "/sistema",
    response_model=MetricasSistemaResponse,
    summary="Métricas globales dinámicas del sistema CDSS",
)
def metricas_globales_sistema(db: DBSession):
    """
    Calcula dinámicamente las métricas globales del sistema sobre la
    fuente de verdad transaccional: operación clínica, tasa de validación
    odontológica, telemetría de inferencia (latencia promedio y p95 frente
    a los SLAs de RNF-01), distribuciones de hallazgos y auditoría forense.
    """
    servicio = ServicioDiagnostico(db)
    data = servicio.obtener_metricas_sistema(ObtenerMetricasSistemaQuery())
    return MetricasSistemaResponse(**data)
