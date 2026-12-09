"""
event_handlers.py
=================
Handlers de eventos de dominio que actualizan los read models CQRS
y la bitácora inmutable de auditoría clínica.

Se ejecutan después de que un comando persiste cambios en el write model.
Mantienen sincronizados rm_cola_revision, rm_historial_paciente,
rm_estadisticas_modelo y auditoria_diagnosticos.
"""

from datetime import datetime, timezone
from uuid import UUID

from sqlalchemy.orm import Session

from app.domain.diagnosticos.events import (
    DiagnosticoRechazado,
    DiagnosticoSugeridoPorIA,
    DiagnosticoValidado,
    SegundaOpinionSolicitada,
)
from app.infrastructure.database.models.auditoria_model import AuditoriaDiagnosticoORM
from app.infrastructure.database.models.read_models.rm_cola import RMColaRevisionORM
from app.infrastructure.database.models.read_models.rm_historial import (
    RMHistorialPacienteORM,
)
from app.infrastructure.read_model.estadisticas_repo import (
    RMEstadisticasModeloRepository,
)


class ActualizarColaRevision:
    """
    Mantiene rm_cola_revision sincronizado.

    - DiagnosticoSugeridoPorIA  → INSERT/UPSERT en la cola
    - SegundaOpinionSolicitada  → marca segunda_opinion=True
    - DiagnosticoValidado       → DELETE de la cola
    - DiagnosticoRechazado      → DELETE de la cola
    """

    def __init__(self, db: Session) -> None:
        self._db = db

    def on_diagnostico_sugerido(
        self,
        event: DiagnosticoSugeridoPorIA,
        paciente_nombre: str,
        tipo_examen: str,
    ) -> None:
        existente = (
            self._db.query(RMColaRevisionORM)
            .filter(RMColaRevisionORM.diagnostico_id == event.diagnostico_id)
            .first()
        )
        if existente is None:
            entrada = RMColaRevisionORM(
                diagnostico_id=event.diagnostico_id,
                paciente_id=event.paciente_id,
                estudio_id=event.estudio_id,
                paciente_nombre=paciente_nombre,
                tipo_examen=tipo_examen,
                confianza_global=event.confianza_global,
                categoria_confianza=event.categoria_confianza,
                segunda_opinion=event.categoria_confianza == "BAJA",
                fecha_generacion=datetime.now(tz=timezone.utc),
            )
            self._db.add(entrada)
        else:
            existente.paciente_nombre = paciente_nombre
            existente.tipo_examen = tipo_examen
            existente.confianza_global = event.confianza_global
            existente.categoria_confianza = event.categoria_confianza
            existente.segunda_opinion = event.categoria_confianza == "BAJA"
        self._db.flush()

    def on_segunda_opinion_solicitada(self, event: SegundaOpinionSolicitada) -> None:
        entrada = (
            self._db.query(RMColaRevisionORM)
            .filter(RMColaRevisionORM.diagnostico_id == event.diagnostico_id)
            .first()
        )
        if entrada:
            entrada.segunda_opinion = True
            self._db.flush()

    def on_diagnostico_validado(self, event: DiagnosticoValidado) -> None:
        self._db.query(RMColaRevisionORM).filter(
            RMColaRevisionORM.diagnostico_id == event.diagnostico_id
        ).delete()
        self._db.flush()

    def on_diagnostico_rechazado(self, event: DiagnosticoRechazado) -> None:
        self._db.query(RMColaRevisionORM).filter(
            RMColaRevisionORM.diagnostico_id == event.diagnostico_id
        ).delete()
        self._db.flush()


class ActualizarHistorial:
    """
    Mantiene rm_historial_paciente sincronizado.

    - DiagnosticoSugeridoPorIA → INSERT/UPSERT con estado SUGERIDO_IA
    - DiagnosticoValidado      → UPDATE estado + fecha_validacion + odontologo
    - DiagnosticoRechazado     → UPDATE estado
    """

    def __init__(self, db: Session) -> None:
        self._db = db

    def on_diagnostico_sugerido(
        self,
        event: DiagnosticoSugeridoPorIA,
        tipo_examen: str,
        fecha_estudio: datetime,
    ) -> None:
        existente = (
            self._db.query(RMHistorialPacienteORM)
            .filter(RMHistorialPacienteORM.diagnostico_id == event.diagnostico_id)
            .first()
        )
        ahora = datetime.now(tz=timezone.utc)
        if existente is None:
            entrada = RMHistorialPacienteORM(
                paciente_id=event.paciente_id,
                estudio_id=event.estudio_id,
                diagnostico_id=event.diagnostico_id,
                fecha_estudio=fecha_estudio,
                tipo_examen=tipo_examen,
                estado_diagnostico="SUGERIDO_IA",
                total_hallazgos=event.total_hallazgos,
                confianza_global=event.confianza_global,
                updated_at=ahora,
            )
            self._db.add(entrada)
        else:
            existente.estado_diagnostico = "SUGERIDO_IA"
            existente.total_hallazgos = event.total_hallazgos
            existente.confianza_global = event.confianza_global
            existente.updated_at = ahora
        self._db.flush()

    def on_diagnostico_validado(
        self,
        event: DiagnosticoValidado,
        odontologo_nombre: str,
    ) -> None:
        entrada = (
            self._db.query(RMHistorialPacienteORM)
            .filter(RMHistorialPacienteORM.diagnostico_id == event.diagnostico_id)
            .first()
        )
        if entrada:
            ahora = datetime.now(tz=timezone.utc)
            entrada.estado_diagnostico = "VALIDADO"
            entrada.odontologo_nombre = odontologo_nombre
            entrada.fecha_validacion = ahora
            entrada.updated_at = ahora
            self._db.flush()

    def on_diagnostico_rechazado(self, event: DiagnosticoRechazado) -> None:
        entrada = (
            self._db.query(RMHistorialPacienteORM)
            .filter(RMHistorialPacienteORM.diagnostico_id == event.diagnostico_id)
            .first()
        )
        if entrada:
            ahora = datetime.now(tz=timezone.utc)
            entrada.estado_diagnostico = "RECHAZADO"
            entrada.fecha_validacion = ahora
            entrada.updated_at = ahora
            self._db.flush()


class ActualizarEstadisticas:
    """
    Mantiene rm_estadisticas_modelo sincronizado de forma 100% idempotente.

    En lugar de acumular contadores incrementales propensos a deriva,
    recalcula exactamente los indicadores del modelo afectado desde la
    tabla transaccional `diagnosticos`.
    """

    def __init__(self, db: Session) -> None:
        self._repo = RMEstadisticasModeloRepository(db)

    def _recalcular(self, modelo_ml_id: UUID | None) -> None:
        if modelo_ml_id is not None:
            self._repo.recalcular_modelo(modelo_ml_id)

    def on_diagnostico_sugerido(
        self,
        evento: DiagnosticoSugeridoPorIA,
    ) -> None:
        self._recalcular(evento.modelo_ml_id)

    def on_diagnostico_validado(
        self,
        evento: DiagnosticoValidado,
        modelo_ml_id: UUID | None,
    ) -> None:
        self._recalcular(modelo_ml_id)

    def on_diagnostico_rechazado(
        self,
        evento: DiagnosticoRechazado,
        modelo_ml_id: UUID | None,
    ) -> None:
        self._recalcular(modelo_ml_id)


class RegistrarAuditoriaDiagnostico:
    """
    Persiste entradas inmutables (append-only) en `auditoria_diagnosticos`
    ante cada validación o rechazo clínico (RF-07 / US-05 / DoD Nivel 4).
    """

    def __init__(self, db: Session) -> None:
        self._db = db

    def on_diagnostico_validado(
        self,
        event: DiagnosticoValidado,
        notas: str | None = None,
    ) -> None:
        registro = AuditoriaDiagnosticoORM(
            diagnostico_id=event.diagnostico_id,
            odontologo_id=event.odontologo_id,
            estado_anterior=event.estado_anterior,
            estado_nuevo="VALIDADO",
            notas=notas if notas is not None else event.notas,
            created_at=datetime.now(tz=timezone.utc),
        )
        self._db.add(registro)
        self._db.flush()

    def on_diagnostico_rechazado(
        self,
        event: DiagnosticoRechazado,
    ) -> None:
        registro = AuditoriaDiagnosticoORM(
            diagnostico_id=event.diagnostico_id,
            odontologo_id=event.odontologo_id,
            estado_anterior=event.estado_anterior,
            estado_nuevo="RECHAZADO",
            notas=event.motivo,
            created_at=datetime.now(tz=timezone.utc),
        )
        self._db.add(registro)
        self._db.flush()