"""
modelo_schemas.py
=================
DTOs Pydantic para los recursos Modelo ML y Métricas del Sistema.

ModeloResponse           → response body GET /modelos
EstadisticasResponse     → response body GET /modelos/{id}/estadisticas
MetricasSistemaResponse  → response body GET /metricas/sistema
"""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel


class ModeloResponse(BaseModel):
    """
    Response body para un modelo ML registrado.
    """

    id: UUID
    nombre: str
    version: str
    tipo: str
    f1_score: float
    precision_score: float
    recall_score: float
    aprobado_produccion: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class EstadisticasResponse(BaseModel):
    """
    Response body para estadísticas dinámicas de un modelo ML en producción.

    Fórmulas clínicas garantizadas:
    - tasa_validacion = total_validados / (total_validados + total_rechazados)
    - tasa_segunda_opinion = total_segunda_opinion / total_diagnosticos
    """

    modelo_ml_id: UUID
    nombre_modelo: str
    version: str
    total_diagnosticos: int
    total_pendientes: int = 0
    total_validados: int
    total_rechazados: int
    total_revisados: int = 0
    total_segunda_opinion: int = 0
    tasa_validacion: float
    tasa_segunda_opinion: float
    confianza_promedio: float | None = None
    total_inferencias: int = 0
    inferencias_completadas: int = 0
    inferencias_fallidas: int = 0
    tasa_exito_inferencias: float = 0.0
    latencia_promedio_ms: float | None = None
    latencia_p95_ms: float | None = None

    model_config = {"from_attributes": True}


class ResumenClinicoMetrics(BaseModel):
    pacientes_totales: int
    pacientes_activos: int
    estudios_totales: int
    estudios_pendientes: int
    estudios_en_analisis: int
    estudios_procesados: int
    imagenes_totales: int


class ResumenDiagnosticosMetrics(BaseModel):
    total_generados: int
    total_pendientes: int
    total_en_revision: int
    total_validados: int
    total_rechazados: int
    total_revisados: int
    total_segunda_opinion: int
    tasa_validacion: float
    tasa_segunda_opinion: float
    confianza_promedio: float | None = None
    tiempo_validacion_promedio_min: float | None = None


class RendimientoIAMetrics(BaseModel):
    total_inferencias: int
    completadas: int
    fallidas: int
    en_proceso: int
    pendientes: int
    tasa_exito: float
    latencia_promedio_ms: float | None = None
    latencia_p95_ms: float | None = None
    sla_cpu_cumplido: bool | None = None
    sla_gpu_cumplido: bool | None = None


class AuditoriaMetrics(BaseModel):
    total_eventos_auditoria: int
    odontologos_autorizados: int
    modelos_registrados: int
    modelos_produccion: int


class MetricasSistemaResponse(BaseModel):
    """
    Response body para métricas globales dinámicas del sistema CDSS.
    """

    generado_en: datetime
    resumen_clinico: ResumenClinicoMetrics
    resumen_diagnosticos: ResumenDiagnosticosMetrics
    rendimiento_ia: RendimientoIAMetrics
    distribucion_confianza: dict[str, int]
    distribucion_severidad: dict[str, int]
    distribucion_patologias: dict[str, int]
    auditoria: AuditoriaMetrics