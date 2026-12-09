"""
test_metricas_sistema.py
========================
Pruebas unitarias e integración en memoria (SQLite) para:
- Cálculo dinámico de métricas por modelo (tasa_validacion excluyendo pendientes,
  tasa_segunda_opinion sobre generados, telemetría de latencia AVG y p95).
- Métricas globales del sistema CDSS (clínicas, diagnósticas, IA, distribuciones y auditoría).
- Sincronización en vivo vía InMemoryEventBus + registrar_handlers:
  rm_cola_revision, rm_historial_paciente, rm_estadisticas_modelo y auditoria_diagnosticos.
- Casos borde (BD vacía, 0 revisiones, división segura por cero, 404 en modelo inexistente).
- Contratos HTTP FastAPI para GET /api/v1/metricas/sistema y GET /api/v1/modelos/{id}/estadisticas.
"""

from datetime import datetime, timedelta, timezone
import os
from uuid import UUID, uuid4

os.environ.setdefault("DATABASE_URL", "postgresql+psycopg2://user:pass@localhost:5432/test_db")
os.environ.setdefault("SECRET_KEY", "unit-test-secret-key")
os.environ.setdefault("MODEL_PATH", "ml/models/best.pt")

from fastapi import FastAPI
from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.ext.compiler import compiles
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.api.routes import metricas as metricas_router
from app.api.routes import modelos as modelos_router
from app.application.commands.rechazar_diagnostico import RechazarDiagnosticoCommand
from app.application.commands.validar_diagnostico import ValidarDiagnosticoCommand
from app.application.handlers.rechazar_diagnostico import RechazarDiagnosticoHandler
from app.application.handlers.validar_diagnostico import ValidarDiagnosticoHandler
from app.domain.diagnosticos.entities import Diagnostico
from app.domain.diagnosticos.value_objects import (
    Hallazgo,
    RegionDental,
    RegistroModeloML,
    Severidad,
    TipoPatologia,
)
from app.infrastructure.database.base import Base
from app.infrastructure.database.connection import get_db
from app.infrastructure.database.models import (
    AuditoriaDiagnosticoORM,
    DiagnosticoORM,
    EstudioORM,
    HallazgoORM,
    ImagenIntraoralORM,
    InferenciaIAORM,
    ModeloMLORM,
    OdontologoORM,
    PacienteORM,
    RMColaRevisionORM,
    RMEstadisticasModeloORM,
    RMHistorialPacienteORM,
)
from app.infrastructure.events.event_bus import InMemoryEventBus
from app.infrastructure.events.registry import registrar_handlers
from app.infrastructure.read_model.estadisticas_repo import (
    RMEstadisticasModeloRepository,
    _calcular_p95,
)
from app.infrastructure.repositories.diagnostico_repo import SQLAlchemyDiagnosticoRepository
from app.infrastructure.repositories.odontologo_repo import SQLAlchemyOdontologoRepository


# Compilador SQLite para columnas PostgreSQL UUID solo en pruebas in-memory
@compiles(PGUUID, "sqlite")
def _compile_pguuid_sqlite(type_, compiler, **kw):
    return "CHAR(36)"


def _patch_uuid_sqlite_processors():
    """Adapta PGUUID para enlazar/leer UUIDs en SQLite en memoria durante tests."""
    orig_bind = PGUUID.bind_processor
    orig_result = PGUUID.result_processor

    def bind_processor(self, dialect):
        if dialect.name == "sqlite":
            def process(value):
                if value is None:
                    return None
                return str(value)
            return process
        return orig_bind(self, dialect)

    def result_processor(self, dialect, coltype):
        if dialect.name == "sqlite":
            def process(value):
                if value is None:
                    return None
                return value if isinstance(value, UUID) else UUID(str(value))
            return process
        return orig_result(self, dialect, coltype)

    PGUUID.bind_processor = bind_processor
    PGUUID.result_processor = result_processor


_patch_uuid_sqlite_processors()


@pytest.fixture()
def db_session():
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def _seed_base_entities(db):
    now = datetime.now(tz=timezone.utc)

    odontologo = OdontologoORM(
        id=uuid4(),
        nombres="Carlos",
        apellidos="Mendoza",
        numero_colegiatura="48291",
        autorizado_validar=True,
        created_at=now - timedelta(days=30),
    )
    modelo = ModeloMLORM(
        id=uuid4(),
        nombre="YOLOv8n-DentalCaries",
        version="1.2.0",
        tipo="YOLO",
        f1_score=0.924,
        precision_score=0.941,
        recall_score=0.908,
        ruta_archivo="ml/models/best.pt",
        aprobado_produccion=True,
        created_at=now - timedelta(days=20),
    )
    modelo_sin_uso = ModeloMLORM(
        id=uuid4(),
        nombre="SVM-Baseline",
        version="0.9.4",
        tipo="SVM",
        f1_score=0.812,
        precision_score=0.835,
        recall_score=0.791,
        ruta_archivo="models/svm.joblib",
        aprobado_produccion=False,
        created_at=now - timedelta(days=15),
    )
    paciente = PacienteORM(
        id=uuid4(),
        dni="75415745",
        nombres="Guillermo",
        apellidos="Sánchez",
        fecha_nacimiento=datetime(1994, 3, 15, tzinfo=timezone.utc),
        sexo="MASCULINO",
        telefono="984512340",
        email="guillermo@clinica.pe",
        estado="ACTIVO",
        created_at=now - timedelta(days=10),
        updated_at=now - timedelta(days=1),
    )
    estudio = EstudioORM(
        id=uuid4(),
        paciente_id=paciente.id,
        tipo_examen="OCLUSAL_MANDIBULAR",
        estado_procesamiento="PROCESADO",
        created_at=now - timedelta(days=2),
        updated_at=now - timedelta(days=1),
    )
    imagen = ImagenIntraoralORM(
        id=uuid4(),
        estudio_id=estudio.id,
        tipo_vista="OCLUSAL_MANDIBULAR",
        formato="JPG",
        ruta_almacenamiento="estudios/demo/foto.jpg",
        hash_sha256="a" * 64,
        calidad_suficiente=True,
        created_at=now - timedelta(days=2),
    )
    db.add_all([odontologo, modelo, modelo_sin_uso, paciente, estudio, imagen])
    db.commit()
    return {
        "odontologo": odontologo,
        "modelo": modelo,
        "modelo_sin_uso": modelo_sin_uso,
        "paciente": paciente,
        "estudio": estudio,
        "imagen": imagen,
        "now": now,
    }


def test_calcular_p95_interpolacion_lineal():
    assert _calcular_p95([]) is None
    assert _calcular_p95([120.0]) == 120.0
    # 10 valores: 10..100 -> pos = 0.95 * 9 = 8.55 -> 90 + 0.55 * 10 = 95.5
    assert _calcular_p95([10, 20, 30, 40, 50, 60, 70, 80, 90, 100]) == 95.5


def test_metricas_globales_bd_vacia_sin_division_por_cero(db_session):
    repo = RMEstadisticasModeloRepository(db_session)
    data = repo.obtener_metricas_globales()

    assert data["resumen_clinico"]["pacientes_totales"] == 0
    assert data["resumen_clinico"]["estudios_totales"] == 0
    assert data["resumen_diagnosticos"]["total_generados"] == 0
    assert data["resumen_diagnosticos"]["tasa_validacion"] == 0.0
    assert data["resumen_diagnosticos"]["tasa_segunda_opinion"] == 0.0
    assert data["resumen_diagnosticos"]["confianza_promedio"] is None
    assert data["resumen_diagnosticos"]["tiempo_validacion_promedio_min"] is None
    assert data["rendimiento_ia"]["total_inferencias"] == 0
    assert data["rendimiento_ia"]["tasa_exito"] == 0.0
    assert data["rendimiento_ia"]["latencia_promedio_ms"] is None
    assert data["rendimiento_ia"]["latencia_p95_ms"] is None
    assert data["rendimiento_ia"]["sla_cpu_cumplido"] is None
    assert data["rendimiento_ia"]["sla_gpu_cumplido"] is None
    assert data["auditoria"]["total_eventos_auditoria"] == 0


def test_formulas_metricas_por_modelo_y_globales(db_session):
    """
    Escenario exacto AC-09.1 / AC-09.4:
    7 diagnósticos: 3 pendientes (1 baja conf), 3 validados (alta conf), 1 rechazado (baja conf).
    - tasa_validacion = 3 / (3 + 1) = 0.75 (excluye pendientes)
    - tasa_segunda_opinion = 2 / 7 = 0.2857 (sobre todos los generados)
    """
    ctx = _seed_base_entities(db_session)
    now = ctx["now"]
    modelo = ctx["modelo"]
    estudio = ctx["estudio"]
    paciente = ctx["paciente"]
    imagen = ctx["imagen"]
    odontologo = ctx["odontologo"]

    # Inferencias: 4 completadas + 1 fallida
    for t_ms in (50.0, 100.0, 150.0, 200.0):
        db_session.add(
            InferenciaIAORM(
                id=uuid4(),
                estudio_id=estudio.id,
                modelo_ml_id=modelo.id,
                estado="COMPLETADO",
                tiempo_ms=t_ms,
                created_at=now - timedelta(hours=2),
                completed_at=now - timedelta(hours=2),
            )
        )
    db_session.add(
        InferenciaIAORM(
            id=uuid4(),
            estudio_id=estudio.id,
            modelo_ml_id=modelo.id,
            estado="FALLIDO",
            error_mensaje="Imagen corrupta",
            created_at=now - timedelta(hours=1),
        )
    )

    specs = [
        ("SUGERIDO_IA", 0.92, "ALTA", False),
        ("SUGERIDO_IA", 0.72, "MEDIA", False),
        ("EN_REVISION", 0.42, "BAJA", False),
        ("VALIDADO", 0.94, "ALTA", True),
        ("VALIDADO", 0.90, "ALTA", True),
        ("VALIDADO", 0.88, "ALTA", True),
        ("RECHAZADO", 0.45, "BAJA", True),
    ]
    for idx, (estado, conf, cat, revisado) in enumerate(specs):
        diag_id = uuid4()
        fecha_gen = now - timedelta(hours=3)
        fecha_val = fecha_gen + timedelta(minutes=30) if revisado else None
        db_session.add(
            DiagnosticoORM(
                id=diag_id,
                estudio_id=estudio.id,
                paciente_id=paciente.id,
                modelo_ml_id=modelo.id,
                odontologo_id=odontologo.id if revisado else None,
                estado=estado,
                confianza_global=conf,
                categoria_confianza=cat,
                fecha_generacion=fecha_gen,
                fecha_validacion=fecha_val,
                created_at=fecha_gen,
                updated_at=fecha_val or fecha_gen,
            )
        )
        db_session.add(
            HallazgoORM(
                id=uuid4(),
                diagnostico_id=diag_id,
                imagen_id=imagen.id,
                tipo_patologia="CARIES" if idx < 6 else "CALCULO_DENTAL",
                severidad="SEVERA" if idx < 2 else ("MODERADA" if idx < 5 else "LEVE"),
                confianza=conf,
                created_at=fecha_gen,
            )
        )

    db_session.commit()

    repo = RMEstadisticasModeloRepository(db_session)

    # 1. Estadísticas detalladas por modelo
    detalle = repo.obtener_estadisticas_detalladas(modelo.id)
    assert detalle is not None
    assert detalle["total_diagnosticos"] == 7
    assert detalle["total_pendientes"] == 3
    assert detalle["total_validados"] == 3
    assert detalle["total_rechazados"] == 1
    assert detalle["total_revisados"] == 4
    assert detalle["total_segunda_opinion"] == 2
    assert detalle["tasa_validacion"] == 0.75
    assert detalle["tasa_segunda_opinion"] == round(2 / 7, 4)
    assert detalle["total_inferencias"] == 5
    assert detalle["inferencias_completadas"] == 4
    assert detalle["inferencias_fallidas"] == 1
    assert detalle["tasa_exito_inferencias"] == 0.8
    assert detalle["latencia_promedio_ms"] == 125.0
    assert detalle["latencia_p95_ms"] == 192.5

    # 2. Modelo sin diagnósticos ni inferencias (AC-09.3)
    vacio = repo.obtener_estadisticas_detalladas(ctx["modelo_sin_uso"].id)
    assert vacio is not None
    assert vacio["total_diagnosticos"] == 0
    assert vacio["total_revisados"] == 0
    assert vacio["tasa_validacion"] == 0.0
    assert vacio["tasa_segunda_opinion"] == 0.0
    assert vacio["latencia_p95_ms"] is None

    # 3. Métricas globales del sistema
    globales = repo.obtener_metricas_globales()
    assert globales["resumen_clinico"]["pacientes_activos"] == 1
    assert globales["resumen_clinico"]["estudios_procesados"] == 1
    assert globales["resumen_clinico"]["imagenes_totales"] == 1
    assert globales["resumen_diagnosticos"]["total_generados"] == 7
    assert globales["resumen_diagnosticos"]["total_pendientes"] == 3
    assert globales["resumen_diagnosticos"]["total_en_revision"] == 1
    assert globales["resumen_diagnosticos"]["tasa_validacion"] == 0.75
    assert globales["resumen_diagnosticos"]["tiempo_validacion_promedio_min"] == 30.0
    assert globales["rendimiento_ia"]["sla_cpu_cumplido"] is True
    assert globales["rendimiento_ia"]["sla_gpu_cumplido"] is True
    assert globales["distribucion_confianza"] == {"ALTA": 4, "MEDIA": 1, "BAJA": 2}
    assert globales["distribucion_severidad"] == {"LEVE": 2, "MODERADA": 3, "SEVERA": 2}
    assert globales["distribucion_patologias"] == {
        "CARIES": 6,
        "FRACTURA": 0,
        "CALCULO_DENTAL": 1,
    }
    assert globales["auditoria"]["odontologos_autorizados"] == 1
    assert globales["auditoria"]["modelos_registrados"] == 2
    assert globales["auditoria"]["modelos_produccion"] == 1


def test_event_bus_actualiza_read_models_estadisticas_y_auditoria(db_session):
    """
    AC-09.2: Ciclo completo con InMemoryEventBus:
    Sugerido (baja conf) -> aparece en cola, historial y rm_estadisticas_modelo
    Validar / Rechazar   -> sale de cola, actualiza historial, recalcula rm_estadisticas_modelo
                            e inserta filas append-only en auditoria_diagnosticos.
    """
    ctx = _seed_base_entities(db_session)
    bus = InMemoryEventBus()
    registrar_handlers(bus, db_session)

    diag_repo = SQLAlchemyDiagnosticoRepository(db_session)
    odon_repo = SQLAlchemyOdontologoRepository(db_session)

    modelo_vo = RegistroModeloML(
        modelo_ml_id=ctx["modelo"].id,
        nombre_modelo=ctx["modelo"].nombre,
        version=ctx["modelo"].version,
        f1_score=ctx["modelo"].f1_score,
    )

    # Crear 2 diagnósticos (uno de confianza BAJA y otro ALTA)
    diag1 = Diagnostico.crear_desde_ia(
        estudio_id=ctx["estudio"].id,
        paciente_id=ctx["paciente"].id,
        modelo=modelo_vo,
        hallazgos=[
            Hallazgo(
                imagen_id=ctx["imagen"].id,
                tipo_patologia=TipoPatologia("CARIES"),
                severidad=Severidad("LEVE"),
                confianza=0.40,
                region=RegionDental(diente_numero=46, cuadrante=4),
            )
        ],
    )
    diag_repo.save(diag1)
    bus.publish(diag1.events)
    diag1.clear_events()

    diag2 = Diagnostico.crear_desde_ia(
        estudio_id=ctx["estudio"].id,
        paciente_id=ctx["paciente"].id,
        modelo=modelo_vo,
        hallazgos=[
            Hallazgo(
                imagen_id=ctx["imagen"].id,
                tipo_patologia=TipoPatologia("CARIES"),
                severidad=Severidad("SEVERA"),
                confianza=0.92,
                region=RegionDental(diente_numero=16, cuadrante=1),
            )
        ],
    )
    diag_repo.save(diag2)
    bus.publish(diag2.events)
    diag2.clear_events()
    db_session.commit()

    # Ambos en cola, 1 con segunda_opinion=True
    cola = db_session.query(RMColaRevisionORM).all()
    assert len(cola) == 2
    assert sum(1 for c in cola if c.segunda_opinion) == 1

    rm_stats = (
        db_session.query(RMEstadisticasModeloORM)
        .filter_by(modelo_ml_id=ctx["modelo"].id)
        .one()
    )
    assert rm_stats.total_diagnosticos == 2
    assert rm_stats.total_validados == 0
    assert rm_stats.total_rechazados == 0
    assert rm_stats.tasa_validacion == 0.0
    assert rm_stats.tasa_segunda_opinion == 0.5

    # Validar diag2 mediante handler con event_bus
    ValidarDiagnosticoHandler(diag_repo, odon_repo, event_bus=bus).handle(
        ValidarDiagnosticoCommand(
            diagnostico_id=diag2.id,
            odontologo_id=ctx["odontologo"].id,
            notas="Caries oclusal confirmada en pieza 16",
        )
    )
    db_session.commit()

    # Rechazar diag1 mediante handler con event_bus
    RechazarDiagnosticoHandler(diag_repo, odon_repo, event_bus=bus).handle(
        RechazarDiagnosticoCommand(
            diagnostico_id=diag1.id,
            odontologo_id=ctx["odontologo"].id,
            motivo="Tinción extrínseca sin cavitación",
        )
    )
    db_session.commit()

    # Cola vacía tras revisar ambos
    assert db_session.query(RMColaRevisionORM).count() == 0

    # Historial actualizado
    historiales = {
        h.diagnostico_id: h.estado_diagnostico
        for h in db_session.query(RMHistorialPacienteORM).all()
    }
    assert historiales[diag2.id] == "VALIDADO"
    assert historiales[diag1.id] == "RECHAZADO"

    # rm_estadisticas_modelo recalculado exactamente (1 validado, 1 rechazado -> 50% validación, 50% 2da opinión)
    db_session.refresh(rm_stats)
    assert rm_stats.total_diagnosticos == 2
    assert rm_stats.total_validados == 1
    assert rm_stats.total_rechazados == 1
    assert rm_stats.tasa_validacion == 0.5
    assert rm_stats.tasa_segunda_opinion == 0.5

    # Auditoría append-only con 2 eventos registrados
    auditorias = db_session.query(AuditoriaDiagnosticoORM).all()
    assert len(auditorias) == 2
    estados_nuevos = {a.diagnostico_id: a.estado_nuevo for a in auditorias}
    assert estados_nuevos[diag2.id] == "VALIDADO"
    assert estados_nuevos[diag1.id] == "RECHAZADO"


def test_endpoints_http_metricas_y_estadisticas(db_session):
    ctx = _seed_base_entities(db_session)

    app = FastAPI()
    app.include_router(modelos_router.router, prefix="/api/v1")
    app.include_router(metricas_router.router, prefix="/api/v1")

    def _override_get_db():
        try:
            yield db_session
        finally:
            pass

    app.dependency_overrides[get_db] = _override_get_db
    client = TestClient(app)

    # 1. GET /api/v1/metricas/sistema -> 200 OK
    resp_global = client.get("/api/v1/metricas/sistema")
    assert resp_global.status_code == 200
    body = resp_global.json()
    assert body["resumen_clinico"]["pacientes_activos"] == 1
    assert body["auditoria"]["modelos_registrados"] == 2
    assert body["resumen_diagnosticos"]["tasa_validacion"] == 0.0

    # 2. GET /api/v1/modelos/{id}/estadisticas -> 200 OK con 0 diagnósticos
    resp_mod = client.get(f"/api/v1/modelos/{ctx['modelo'].id}/estadisticas")
    assert resp_mod.status_code == 200
    items = resp_mod.json()
    assert len(items) == 1
    assert items[0]["total_diagnosticos"] == 0
    assert items[0]["tasa_validacion"] == 0.0

    # 3. GET /api/v1/modelos/{uuid_inexistente}/estadisticas -> 404 Not Found
    resp_404 = client.get(f"/api/v1/modelos/{uuid4()}/estadisticas")
    assert resp_404.status_code == 404
