"""
metricas_sistema.py
===================
Query para obtener las métricas globales dinámicas del sistema CDSS.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class ObtenerMetricasSistemaQuery:
    """
    Intención de lectura: métricas globales operativas, clínicas y de
    telemetría ML calculadas dinámicamente desde la base de datos.
    """
    pass
