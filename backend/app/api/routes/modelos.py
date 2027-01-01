"""
modelos.py
==========
Router FastAPI para el recurso Modelo ML.

Endpoints:
    GET /modelos                    → listar modelos registrados
    GET /modelos/{id}/estadisticas  → estadísticas dinámicas de producción
"""

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status

from app.api.schemas.modelo_schemas import EstadisticasResponse, ModeloResponse
from app.application.queries.estadisticas_modelo import ObtenerEstadisticasModeloQuery
from app.application.services.diagnostico_service import ServicioDiagnostico
from app.core.config.dependencies import DBSession, get_modelo_repository
from app.infrastructure.repositories.modelo_repo import SQLAlchemyModeloMLRepository

router = APIRouter(prefix="/modelos", tags=["Modelos ML"])


@router.get(
    "/",
    response_model=list[ModeloResponse],
    summary="Listar modelos ML registrados",
)
def listar_modelos(
    repo: SQLAlchemyModeloMLRepository = Depends(get_modelo_repository),
):
    """
    Lista todos los modelos ML registrados en el sistema.

    Returns
    -------
    list[ModeloResponse]
        Lista de modelos con sus métricas de entrenamiento.
    """
    rows = repo.list_all_orm()
    return [
        ModeloResponse(
            id=r.id,
            nombre=r.nombre,
            version=r.version,
            tipo=r.tipo,
            f1_score=r.f1_score,
            precision_score=r.precision_score,
            recall_score=r.recall_score,
            aprobado_produccion=r.aprobado_produccion,
            created_at=r.created_at,
        )
        for r in rows
    ]


@router.get(
    "/{modelo_id}/estadisticas",
    response_model=list[EstadisticasResponse],
    summary="Estadísticas dinámicas de producción de un modelo",
)
def estadisticas_modelo(
    modelo_id: UUID,
    db: DBSession,
):
    """
    Retorna estadísticas dinámicas de rendimiento de un modelo en producción,
    calculadas directamente sobre diagnósticos e inferencias reales.

    Parameters
    ----------
    modelo_id : UUID
        ID del modelo en `modelos_ml`.

    Returns
    -------
    list[EstadisticasResponse]
        Estadísticas del modelo.

    Raises
    ------
    HTTPException 404
        Si el modelo ML no existe.
    """
    servicio = ServicioDiagnostico(db)
    resultados = servicio.obtener_estadisticas_modelo(
        ObtenerEstadisticasModeloQuery(modelo_ml_id=modelo_id)
    )
    if not resultados:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No se encontró el modelo de análisis solicitado.",
        )
    return [EstadisticasResponse(**r) for r in resultados]