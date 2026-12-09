"""
registry.py
===========
Registro de handlers de eventos de dominio.

Conecta cada tipo de evento con su handler correspondiente.
Este es el único lugar del sistema donde se declara
qué handler reacciona a qué evento.

Uso:
    Por cada transacción (request FastAPI o worker):

        bus = InMemoryEventBus()
        registrar_handlers(bus, db)
"""

import logging

from sqlalchemy.orm import Session

from app.application.handlers.event_handlers import (
    ActualizarColaRevision,
    ActualizarEstadisticas,
    ActualizarHistorial,
    RegistrarAuditoriaDiagnostico,
)
from app.domain.diagnosticos.events import (
    DiagnosticoRechazado,
    DiagnosticoSugeridoPorIA,
    DiagnosticoValidado,
    SegundaOpinionSolicitada,
)
from app.infrastructure.events.event_bus import InMemoryEventBus

logger = logging.getLogger(__name__)


def registrar_handlers(bus: InMemoryEventBus, db: Session) -> None:
    """
    Registra todos los handlers de eventos en el bus ligado a una sesión `db`.

    Mapa de eventos → efectos:

    DiagnosticoSugeridoPorIA:
        → rm_cola_revision       (INSERT/UPSERT entrada nueva)
        → rm_historial_paciente  (INSERT/UPSERT con estado SUGERIDO_IA)
        → rm_estadisticas_modelo (recálculo idempotente)

    SegundaOpinionSolicitada:
        → rm_cola_revision       (UPDATE segunda_opinion=True)

    DiagnosticoValidado:
        → rm_cola_revision       (DELETE — sale de la cola)
        → rm_historial_paciente  (UPDATE estado + odontólogo)
        → rm_estadisticas_modelo (recálculo idempotente)
        → auditoria_diagnosticos (INSERT append-only)

    DiagnosticoRechazado:
        → rm_cola_revision       (DELETE — sale de la cola)
        → rm_historial_paciente  (UPDATE estado)
        → rm_estadisticas_modelo (recálculo idempotente)
        → auditoria_diagnosticos (INSERT append-only)
    """
    cola = ActualizarColaRevision(db)
    historial = ActualizarHistorial(db)
    stats = ActualizarEstadisticas(db)
    auditoria = RegistrarAuditoriaDiagnostico(db)

    def _on_sugerido(event: DiagnosticoSugeridoPorIA) -> None:
        from app.infrastructure.database.models.estudio_model import EstudioORM
        from app.infrastructure.database.models.paciente_model import PacienteORM

        paciente = db.get(PacienteORM, event.paciente_id)
        estudio = db.get(EstudioORM, event.estudio_id)

        paciente_nombre = (
            f"{paciente.nombres} {paciente.apellidos}"
            if paciente
            else "Desconocido"
        )
        tipo_examen = estudio.tipo_examen if estudio else "DESCONOCIDO"
        fecha_estudio = estudio.created_at if estudio else event.occurred_on

        cola.on_diagnostico_sugerido(event, paciente_nombre, tipo_examen)
        historial.on_diagnostico_sugerido(event, tipo_examen, fecha_estudio)
        stats.on_diagnostico_sugerido(event)

    bus.subscribe(DiagnosticoSugeridoPorIA, _on_sugerido)

    bus.subscribe(
        SegundaOpinionSolicitada,
        cola.on_segunda_opinion_solicitada,
    )

    def _on_validado(event: DiagnosticoValidado) -> None:
        from app.infrastructure.database.models.diagnostico_model import (
            DiagnosticoORM,
            OdontologoORM,
        )

        odontologo = db.get(OdontologoORM, event.odontologo_id)
        odontologo_nombre = (
            f"Dr(a). {odontologo.nombres} {odontologo.apellidos}"
            if odontologo
            else "Desconocido"
        )

        diagnostico = db.get(DiagnosticoORM, event.diagnostico_id)
        modelo_ml_id = diagnostico.modelo_ml_id if diagnostico else None
        notas = (
            event.notas
            if event.notas is not None
            else (diagnostico.notas_validacion if diagnostico else None)
        )

        cola.on_diagnostico_validado(event)
        historial.on_diagnostico_validado(event, odontologo_nombre)
        stats.on_diagnostico_validado(event, modelo_ml_id=modelo_ml_id)
        auditoria.on_diagnostico_validado(event, notas=notas)

    bus.subscribe(DiagnosticoValidado, _on_validado)

    def _on_rechazado(event: DiagnosticoRechazado) -> None:
        from app.infrastructure.database.models.diagnostico_model import DiagnosticoORM

        diagnostico = db.get(DiagnosticoORM, event.diagnostico_id)
        modelo_ml_id = diagnostico.modelo_ml_id if diagnostico else None

        cola.on_diagnostico_rechazado(event)
        historial.on_diagnostico_rechazado(event)
        stats.on_diagnostico_rechazado(event, modelo_ml_id=modelo_ml_id)
        auditoria.on_diagnostico_rechazado(event)

    bus.subscribe(DiagnosticoRechazado, _on_rechazado)

    logger.debug("Event handlers registrados para sesión activa.")