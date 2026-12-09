"""
estadisticas_repo.py
====================
Repositorio de métricas dinámicas y read model `rm_estadisticas_modelo`.

Calcula métricas clínicas y telemetría de inferencia directamente sobre
la fuente de verdad transaccional (`diagnosticos`, `inferencias_ia`,
`hallazgos`, `estudios_imagenologicos`, `pacientes`, `auditoria_diagnosticos`)
y mantiene `rm_estadisticas_modelo` sincronizado de forma idempotente.
"""

from datetime import datetime, timezone
import math
from uuid import UUID

from sqlalchemy import case, func
from sqlalchemy.orm import Session

from app.infrastructure.database.models.auditoria_model import AuditoriaDiagnosticoORM
from app.infrastructure.database.models.diagnostico_model import (
    DiagnosticoORM,
    HallazgoORM,
    ModeloMLORM,
    OdontologoORM,
)
from app.infrastructure.database.models.estudio_model import (
    EstudioORM,
    ImagenIntraoralORM,
)
from app.infrastructure.database.models.inferencia_model import InferenciaIAORM
from app.infrastructure.database.models.paciente_model import PacienteORM
from app.infrastructure.database.models.read_models.rm_estadisticas import (
    RMEstadisticasModeloORM,
)

SLA_GPU_MS = 300.0
SLA_CPU_MS = 1500.0


def _calcular_p95(valores: list[float]) -> float | None:
    """
    Calcula el percentil 95 con interpolación lineal continua
    (equivalente a PERCENTILE_CONT(0.95) de PostgreSQL).
    """
    if not valores:
        return None
    ordenados = sorted(float(v) for v in valores)
    n = len(ordenados)
    if n == 1:
        return round(ordenados[0], 2)
    pos = 0.95 * (n - 1)
    bajo = math.floor(pos)
    alto = math.ceil(pos)
    if bajo == alto:
        return round(ordenados[bajo], 2)
    frac = pos - bajo
    interpolado = ordenados[bajo] + frac * (ordenados[alto] - ordenados[bajo])
    return round(interpolado, 2)


def _as_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


class RMEstadisticasModeloRepository:
    """
    Repositorio para estadísticas dinámicas por modelo y métricas globales del sistema.

    Garantiza:
    - Cero hardcodeo y cero deriva matemática.
    - Fórmulas clínicas exactas:
        * tasa_validacion = total_validados / (total_validados + total_rechazados)
        * tasa_segunda_opinion = total_segunda_opinion / total_diagnosticos
    - Compatibilidad total con PostgreSQL 15+ (producción) y SQLite (tests).
    """

    def __init__(self, db: Session) -> None:
        self._db = db

    def _is_postgres(self) -> bool:
        bind = self._db.get_bind()
        return bind is not None and bind.dialect.name == "postgresql"

    def _calcular_latencia_p95(self, modelo_ml_id: UUID | None = None) -> float | None:
        base_filter = [
            InferenciaIAORM.estado == "COMPLETADO",
            InferenciaIAORM.tiempo_ms.isnot(None),
        ]
        if modelo_ml_id is not None:
            base_filter.append(InferenciaIAORM.modelo_ml_id == modelo_ml_id)

        if self._is_postgres():
            valor = (
                self._db.query(
                    func.percentile_cont(0.95).within_group(InferenciaIAORM.tiempo_ms)
                )
                .filter(*base_filter)
                .scalar()
            )
            return round(float(valor), 2) if valor is not None else None

        tiempos = [
            row[0]
            for row in self._db.query(InferenciaIAORM.tiempo_ms)
            .filter(*base_filter)
            .all()
        ]
        return _calcular_p95(tiempos)

    def _calcular_tiempo_validacion_promedio_min(self) -> float | None:
        rows = (
            self._db.query(
                DiagnosticoORM.fecha_generacion,
                DiagnosticoORM.fecha_validacion,
            )
            .filter(
                DiagnosticoORM.estado.in_(("VALIDADO", "RECHAZADO")),
                DiagnosticoORM.fecha_validacion.isnot(None),
                DiagnosticoORM.fecha_generacion.isnot(None),
            )
            .all()
        )
        if not rows:
            return None

        duraciones_min: list[float] = []
        for fecha_gen, fecha_val in rows:
            delta_seg = (_as_utc(fecha_val) - _as_utc(fecha_gen)).total_seconds()
            if delta_seg >= 0:
                duraciones_min.append(delta_seg / 60.0)

        if not duraciones_min:
            return None
        return round(sum(duraciones_min) / len(duraciones_min), 2)

    def get_by_modelo_id(
        self,
        modelo_ml_id: UUID,
    ) -> RMEstadisticasModeloORM | None:
        """Retorna la fila materializada en rm_estadisticas_modelo para un modelo."""
        return (
            self._db.query(RMEstadisticasModeloORM)
            .filter(RMEstadisticasModeloORM.modelo_ml_id == modelo_ml_id)
            .first()
        )

    def get_all(self) -> list[RMEstadisticasModeloORM]:
        """Retorna todas las filas materializadas en rm_estadisticas_modelo."""
        return (
            self._db.query(RMEstadisticasModeloORM)
            .order_by(RMEstadisticasModeloORM.nombre_modelo)
            .all()
        )

    def get_mejor_modelo(self) -> RMEstadisticasModeloORM | None:
        """Retorna el modelo con mayor tasa de validación en producción."""
        return (
            self._db.query(RMEstadisticasModeloORM)
            .filter(
                (RMEstadisticasModeloORM.total_validados + RMEstadisticasModeloORM.total_rechazados)
                > 0
            )
            .order_by(RMEstadisticasModeloORM.tasa_validacion.desc())
            .first()
        )

    def _agregar_diagnosticos_modelo(self, modelo_ml_id: UUID) -> dict:
        row = (
            self._db.query(
                func.count(DiagnosticoORM.id).label("total_diagnosticos"),
                func.coalesce(
                    func.sum(
                        case(
                            (DiagnosticoORM.estado.in_(("SUGERIDO_IA", "EN_REVISION")), 1),
                            else_=0,
                        )
                    ),
                    0,
                ).label("total_pendientes"),
                func.coalesce(
                    func.sum(case((DiagnosticoORM.estado == "VALIDADO", 1), else_=0)),
                    0,
                ).label("total_validados"),
                func.coalesce(
                    func.sum(case((DiagnosticoORM.estado == "RECHAZADO", 1), else_=0)),
                    0,
                ).label("total_rechazados"),
                func.coalesce(
                    func.sum(
                        case((DiagnosticoORM.categoria_confianza == "BAJA", 1), else_=0)
                    ),
                    0,
                ).label("total_segunda_opinion"),
                func.avg(DiagnosticoORM.confianza_global).label("confianza_promedio"),
            )
            .filter(DiagnosticoORM.modelo_ml_id == modelo_ml_id)
            .one()
        )

        total_diagnosticos = int(row.total_diagnosticos or 0)
        total_pendientes = int(row.total_pendientes or 0)
        total_validados = int(row.total_validados or 0)
        total_rechazados = int(row.total_rechazados or 0)
        total_revisados = total_validados + total_rechazados
        total_segunda_opinion = int(row.total_segunda_opinion or 0)

        tasa_validacion = (
            round(total_validados / total_revisados, 4) if total_revisados > 0 else 0.0
        )
        tasa_segunda_opinion = (
            round(total_segunda_opinion / total_diagnosticos, 4)
            if total_diagnosticos > 0
            else 0.0
        )
        confianza_promedio = (
            round(float(row.confianza_promedio), 4)
            if row.confianza_promedio is not None
            else None
        )

        return {
            "total_diagnosticos": total_diagnosticos,
            "total_pendientes": total_pendientes,
            "total_validados": total_validados,
            "total_rechazados": total_rechazados,
            "total_revisados": total_revisados,
            "total_segunda_opinion": total_segunda_opinion,
            "tasa_validacion": tasa_validacion,
            "tasa_segunda_opinion": tasa_segunda_opinion,
            "confianza_promedio": confianza_promedio,
        }

    def _agregar_inferencias_modelo(self, modelo_ml_id: UUID) -> dict:
        row = (
            self._db.query(
                func.count(InferenciaIAORM.id).label("total_inferencias"),
                func.coalesce(
                    func.sum(case((InferenciaIAORM.estado == "COMPLETADO", 1), else_=0)),
                    0,
                ).label("inferencias_completadas"),
                func.coalesce(
                    func.sum(case((InferenciaIAORM.estado == "FALLIDO", 1), else_=0)),
                    0,
                ).label("inferencias_fallidas"),
                func.avg(
                    case(
                        (InferenciaIAORM.estado == "COMPLETADO", InferenciaIAORM.tiempo_ms),
                        else_=None,
                    )
                ).label("latencia_promedio_ms"),
            )
            .filter(InferenciaIAORM.modelo_ml_id == modelo_ml_id)
            .one()
        )

        total_inferencias = int(row.total_inferencias or 0)
        completadas = int(row.inferencias_completadas or 0)
        fallidas = int(row.inferencias_fallidas or 0)
        terminadas = completadas + fallidas
        tasa_exito = round(completadas / terminadas, 4) if terminadas > 0 else 0.0
        latencia_promedio_ms = (
            round(float(row.latencia_promedio_ms), 2)
            if row.latencia_promedio_ms is not None
            else None
        )
        latencia_p95_ms = self._calcular_latencia_p95(modelo_ml_id=modelo_ml_id)

        return {
            "total_inferencias": total_inferencias,
            "inferencias_completadas": completadas,
            "inferencias_fallidas": fallidas,
            "tasa_exito_inferencias": tasa_exito,
            "latencia_promedio_ms": latencia_promedio_ms,
            "latencia_p95_ms": latencia_p95_ms,
        }

    def recalcular_modelo(self, modelo_ml_id: UUID) -> RMEstadisticasModeloORM | None:
        """
        Recalcula de forma idempotente la proyección `rm_estadisticas_modelo`
        para un modelo específico leyendo desde `diagnosticos`.
        """
        modelo = self._db.get(ModeloMLORM, modelo_ml_id)
        if modelo is None:
            return None

        agregados = self._agregar_diagnosticos_modelo(modelo_ml_id)
        ahora = datetime.now(tz=timezone.utc)

        stats = self.get_by_modelo_id(modelo_ml_id)
        if stats is None:
            stats = RMEstadisticasModeloORM(
                modelo_ml_id=modelo.id,
                nombre_modelo=modelo.nombre,
                version=modelo.version,
                total_diagnosticos=agregados["total_diagnosticos"],
                total_validados=agregados["total_validados"],
                total_rechazados=agregados["total_rechazados"],
                tasa_validacion=agregados["tasa_validacion"],
                tasa_segunda_opinion=agregados["tasa_segunda_opinion"],
                updated_at=ahora,
            )
            self._db.add(stats)
        else:
            stats.nombre_modelo = modelo.nombre
            stats.version = modelo.version
            stats.total_diagnosticos = agregados["total_diagnosticos"]
            stats.total_validados = agregados["total_validados"]
            stats.total_rechazados = agregados["total_rechazados"]
            stats.tasa_validacion = agregados["tasa_validacion"]
            stats.tasa_segunda_opinion = agregados["tasa_segunda_opinion"]
            stats.updated_at = ahora

        self._db.flush()
        return stats

    def recalcular_todos(self) -> list[RMEstadisticasModeloORM]:
        """Recalcula `rm_estadisticas_modelo` para todos los modelos registrados."""
        modelos = self._db.query(ModeloMLORM).order_by(ModeloMLORM.nombre).all()
        resultados: list[RMEstadisticasModeloORM] = []
        for modelo in modelos:
            stats = self.recalcular_modelo(modelo.id)
            if stats is not None:
                resultados.append(stats)
        return resultados

    def obtener_estadisticas_detalladas(self, modelo_ml_id: UUID) -> dict | None:
        """
        Retorna estadísticas clínicas y telemetría de inferencia en vivo
        para un modelo ML específico. Retorna None si el modelo no existe.
        """
        modelo = self._db.get(ModeloMLORM, modelo_ml_id)
        if modelo is None:
            return None

        diag_stats = self._agregar_diagnosticos_modelo(modelo_ml_id)
        inf_stats = self._agregar_inferencias_modelo(modelo_ml_id)

        return {
            "modelo_ml_id": str(modelo.id),
            "nombre_modelo": modelo.nombre,
            "version": modelo.version,
            **diag_stats,
            **inf_stats,
        }

    def obtener_estadisticas_todos_detalladas(self) -> list[dict]:
        """Retorna estadísticas detalladas en vivo para todos los modelos registrados."""
        modelos = self._db.query(ModeloMLORM).order_by(ModeloMLORM.nombre).all()
        resultados: list[dict] = []
        for modelo in modelos:
            detalle = self.obtener_estadisticas_detalladas(modelo.id)
            if detalle is not None:
                resultados.append(detalle)
        return resultados

    def obtener_metricas_globales(self) -> dict:
        """
        Calcula dinámicamente las métricas globales del sistema CDSS
        (clínicas, diagnósticas, telemetría de inferencia, distribuciones y auditoría).
        """
        # 1. Pacientes
        pac_row = self._db.query(
            func.count(PacienteORM.id).label("totales"),
            func.coalesce(
                func.sum(case((PacienteORM.estado == "ACTIVO", 1), else_=0)),
                0,
            ).label("activos"),
        ).one()

        # 2. Estudios e Imágenes
        est_row = self._db.query(
            func.count(EstudioORM.id).label("totales"),
            func.coalesce(
                func.sum(
                    case((EstudioORM.estado_procesamiento == "PENDIENTE", 1), else_=0)
                ),
                0,
            ).label("pendientes"),
            func.coalesce(
                func.sum(
                    case((EstudioORM.estado_procesamiento == "EN_ANALISIS", 1), else_=0)
                ),
                0,
            ).label("en_analisis"),
            func.coalesce(
                func.sum(
                    case((EstudioORM.estado_procesamiento == "PROCESADO", 1), else_=0)
                ),
                0,
            ).label("procesados"),
        ).one()

        imagenes_totales = int(self._db.query(func.count(ImagenIntraoralORM.id)).scalar() or 0)

        # 3. Diagnósticos globales + distribución de confianza
        diag_row = self._db.query(
            func.count(DiagnosticoORM.id).label("total_generados"),
            func.coalesce(
                func.sum(case((DiagnosticoORM.estado == "SUGERIDO_IA", 1), else_=0)),
                0,
            ).label("sugeridos"),
            func.coalesce(
                func.sum(case((DiagnosticoORM.estado == "EN_REVISION", 1), else_=0)),
                0,
            ).label("en_revision"),
            func.coalesce(
                func.sum(case((DiagnosticoORM.estado == "VALIDADO", 1), else_=0)),
                0,
            ).label("validados"),
            func.coalesce(
                func.sum(case((DiagnosticoORM.estado == "RECHAZADO", 1), else_=0)),
                0,
            ).label("rechazados"),
            func.coalesce(
                func.sum(case((DiagnosticoORM.categoria_confianza == "ALTA", 1), else_=0)),
                0,
            ).label("conf_alta"),
            func.coalesce(
                func.sum(case((DiagnosticoORM.categoria_confianza == "MEDIA", 1), else_=0)),
                0,
            ).label("conf_media"),
            func.coalesce(
                func.sum(case((DiagnosticoORM.categoria_confianza == "BAJA", 1), else_=0)),
                0,
            ).label("conf_baja"),
            func.avg(DiagnosticoORM.confianza_global).label("confianza_promedio"),
        ).one()

        total_generados = int(diag_row.total_generados or 0)
        sugeridos = int(diag_row.sugeridos or 0)
        en_revision = int(diag_row.en_revision or 0)
        total_pendientes = sugeridos + en_revision
        total_validados = int(diag_row.validados or 0)
        total_rechazados = int(diag_row.rechazados or 0)
        total_revisados = total_validados + total_rechazados
        conf_alta = int(diag_row.conf_alta or 0)
        conf_media = int(diag_row.conf_media or 0)
        conf_baja = int(diag_row.conf_baja or 0)

        tasa_validacion = (
            round(total_validados / total_revisados, 4) if total_revisados > 0 else 0.0
        )
        tasa_segunda_opinion = (
            round(conf_baja / total_generados, 4) if total_generados > 0 else 0.0
        )
        confianza_promedio = (
            round(float(diag_row.confianza_promedio), 4)
            if diag_row.confianza_promedio is not None
            else None
        )
        tiempo_validacion_promedio_min = self._calcular_tiempo_validacion_promedio_min()

        # 4. Telemetría de Inferencias IA (RNF-01)
        inf_row = self._db.query(
            func.count(InferenciaIAORM.id).label("total"),
            func.coalesce(
                func.sum(case((InferenciaIAORM.estado == "COMPLETADO", 1), else_=0)),
                0,
            ).label("completadas"),
            func.coalesce(
                func.sum(case((InferenciaIAORM.estado == "FALLIDO", 1), else_=0)),
                0,
            ).label("fallidas"),
            func.coalesce(
                func.sum(case((InferenciaIAORM.estado == "EN_PROCESO", 1), else_=0)),
                0,
            ).label("en_proceso"),
            func.coalesce(
                func.sum(case((InferenciaIAORM.estado == "PENDIENTE", 1), else_=0)),
                0,
            ).label("pendientes"),
            func.avg(
                case(
                    (InferenciaIAORM.estado == "COMPLETADO", InferenciaIAORM.tiempo_ms),
                    else_=None,
                )
            ).label("latencia_promedio_ms"),
        ).one()

        inf_total = int(inf_row.total or 0)
        inf_completadas = int(inf_row.completadas or 0)
        inf_fallidas = int(inf_row.fallidas or 0)
        inf_en_proceso = int(inf_row.en_proceso or 0)
        inf_pendientes = int(inf_row.pendientes or 0)
        inf_terminadas = inf_completadas + inf_fallidas
        tasa_exito = (
            round(inf_completadas / inf_terminadas, 4) if inf_terminadas > 0 else 0.0
        )
        latencia_promedio_ms = (
            round(float(inf_row.latencia_promedio_ms), 2)
            if inf_row.latencia_promedio_ms is not None
            else None
        )
        latencia_p95_ms = self._calcular_latencia_p95(modelo_ml_id=None)

        sla_cpu_cumplido = (
            latencia_p95_ms <= SLA_CPU_MS if latencia_p95_ms is not None else None
        )
        sla_gpu_cumplido = (
            latencia_p95_ms <= SLA_GPU_MS if latencia_p95_ms is not None else None
        )

        # 5. Distribuciones de Hallazgos (Severidad y Patología)
        hal_row = self._db.query(
            func.coalesce(
                func.sum(case((HallazgoORM.severidad == "LEVE", 1), else_=0)), 0
            ).label("sev_leve"),
            func.coalesce(
                func.sum(case((HallazgoORM.severidad == "MODERADA", 1), else_=0)), 0
            ).label("sev_moderada"),
            func.coalesce(
                func.sum(case((HallazgoORM.severidad == "SEVERA", 1), else_=0)), 0
            ).label("sev_severa"),
            func.coalesce(
                func.sum(case((HallazgoORM.tipo_patologia == "CARIES", 1), else_=0)), 0
            ).label("pat_caries"),
            func.coalesce(
                func.sum(case((HallazgoORM.tipo_patologia == "FRACTURA", 1), else_=0)),
                0,
            ).label("pat_fractura"),
            func.coalesce(
                func.sum(
                    case((HallazgoORM.tipo_patologia == "CALCULO_DENTAL", 1), else_=0)
                ),
                0,
            ).label("pat_calculo"),
        ).one()

        # 6. Gobernanza y Auditoría Forense
        total_eventos_auditoria = int(
            self._db.query(func.count(AuditoriaDiagnosticoORM.id)).scalar() or 0
        )
        odontologos_autorizados = int(
            self._db.query(func.count(OdontologoORM.id))
            .filter(OdontologoORM.autorizado_validar == True)
            .scalar()
            or 0
        )
        mod_row = self._db.query(
            func.count(ModeloMLORM.id).label("registrados"),
            func.coalesce(
                func.sum(case((ModeloMLORM.aprobado_produccion == True, 1), else_=0)),
                0,
            ).label("produccion"),
        ).one()

        return {
            "generado_en": datetime.now(tz=timezone.utc),
            "resumen_clinico": {
                "pacientes_totales": int(pac_row.totales or 0),
                "pacientes_activos": int(pac_row.activos or 0),
                "estudios_totales": int(est_row.totales or 0),
                "estudios_pendientes": int(est_row.pendientes or 0),
                "estudios_en_analisis": int(est_row.en_analisis or 0),
                "estudios_procesados": int(est_row.procesados or 0),
                "imagenes_totales": imagenes_totales,
            },
            "resumen_diagnosticos": {
                "total_generados": total_generados,
                "total_pendientes": total_pendientes,
                "total_en_revision": en_revision,
                "total_validados": total_validados,
                "total_rechazados": total_rechazados,
                "total_revisados": total_revisados,
                "total_segunda_opinion": conf_baja,
                "tasa_validacion": tasa_validacion,
                "tasa_segunda_opinion": tasa_segunda_opinion,
                "confianza_promedio": confianza_promedio,
                "tiempo_validacion_promedio_min": tiempo_validacion_promedio_min,
            },
            "rendimiento_ia": {
                "total_inferencias": inf_total,
                "completadas": inf_completadas,
                "fallidas": inf_fallidas,
                "en_proceso": inf_en_proceso,
                "pendientes": inf_pendientes,
                "tasa_exito": tasa_exito,
                "latencia_promedio_ms": latencia_promedio_ms,
                "latencia_p95_ms": latencia_p95_ms,
                "sla_cpu_cumplido": sla_cpu_cumplido,
                "sla_gpu_cumplido": sla_gpu_cumplido,
            },
            "distribucion_confianza": {
                "ALTA": conf_alta,
                "MEDIA": conf_media,
                "BAJA": conf_baja,
            },
            "distribucion_severidad": {
                "LEVE": int(hal_row.sev_leve or 0),
                "MODERADA": int(hal_row.sev_moderada or 0),
                "SEVERA": int(hal_row.sev_severa or 0),
            },
            "distribucion_patologias": {
                "CARIES": int(hal_row.pat_caries or 0),
                "FRACTURA": int(hal_row.pat_fractura or 0),
                "CALCULO_DENTAL": int(hal_row.pat_calculo or 0),
            },
            "auditoria": {
                "total_eventos_auditoria": total_eventos_auditoria,
                "odontologos_autorizados": odontologos_autorizados,
                "modelos_registrados": int(mod_row.registrados or 0),
                "modelos_produccion": int(mod_row.produccion or 0),
            },
        }