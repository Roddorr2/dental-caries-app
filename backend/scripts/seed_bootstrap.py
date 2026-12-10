"""
seed_bootstrap.py
=================
Seeder mínimo e idempotente de catálogo para producción, pruebas y desarrollo.

Siembra únicamente las tablas base requeridas para que el sistema opere:
- `odontologos`: profesionales colegiados habilitados para validar diagnósticos.
- `modelos_ml`: registro del modelo detector oficial (`settings.MODEL_PATH`).

NO inserta pacientes, estudios, imágenes ni diagnósticos ficticios.

Uso:
    python scripts/seed_bootstrap.py
"""

from datetime import datetime, timedelta, timezone
import logging
from pathlib import Path
import sys
import uuid

from sqlalchemy.orm import Session

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.core.config.settings import settings  # noqa: E402
from app.infrastructure.database.connection import SessionLocal  # noqa: E402
import app.infrastructure.database.models as models  # noqa: E402

logger = logging.getLogger("dental_seeder")

SEED_NAMESPACE = uuid.UUID("3f82a174-8b65-4f32-9cb1-e87f5492bc30")


def gen_uuid(category: str, key: str) -> uuid.UUID:
    """Genera un UUID v5 determinista basado en categoría y clave única."""
    return uuid.uuid5(SEED_NAMESPACE, f"{category}:{key}")


def seed_odontologos(db: Session) -> dict[str, models.OdontologoORM]:
    """Siembra odontólogos colegiados (idempotente)."""
    logger.info("Sembrando Odontólogos Colegiados...")
    now = datetime.now(timezone.utc)
    odontologos_data = [
        {
            "key": "mendoza",
            "colegiatura": "48291",
            "nombres": "Carlos Enrique",
            "apellidos": "Mendoza Alva",
            "autorizado": True,
        },
        {
            "key": "vega",
            "colegiatura": "39182",
            "nombres": "Patricia Elena",
            "apellidos": "Vega Morales",
            "autorizado": True,
        },
        {
            "key": "salazar",
            "colegiatura": "51204",
            "nombres": "Andrés Fernando",
            "apellidos": "Salazar Benavides",
            "autorizado": True,
        },
        {
            "key": "ramos",
            "colegiatura": "62019",
            "nombres": "Lucía Beatriz",
            "apellidos": "Ramos Chávez",
            "autorizado": False,
        },
    ]

    result = {}
    for data in odontologos_data:
        oid = gen_uuid("odontologo", data["colegiatura"])
        obj = db.query(models.OdontologoORM).filter_by(id=oid).first()
        if not obj:
            obj = models.OdontologoORM(
                id=oid,
                nombres=data["nombres"],
                apellidos=data["apellidos"],
                numero_colegiatura=data["colegiatura"],
                autorizado_validar=data["autorizado"],
                created_at=now - timedelta(days=120),
            )
            db.add(obj)
        else:
            obj.nombres = data["nombres"]
            obj.apellidos = data["apellidos"]
            obj.numero_colegiatura = data["colegiatura"]
            obj.autorizado_validar = data["autorizado"]
        result[data["key"]] = obj

    db.commit()
    logger.info("  %d odontólogos listos.", len(result))
    return result


def seed_modelos_ml(
    db: Session,
    *,
    solo_produccion: bool = False,
) -> dict[str, models.ModeloMLORM]:
    """Siembra el registro de modelos ML/DL (idempotente)."""
    logger.info("Sembrando Modelos ML/DL...")
    now = datetime.now(timezone.utc)
    modelos_data = [
        {
            "key": "yolo_v8n",
            "nombre": "YOLOv8n-DentalCaries",
            "version": "1.2.0",
            "tipo": "YOLO",
            "f1_score": 0.924,
            "precision_score": 0.941,
            "recall_score": 0.908,
            "ruta_archivo": settings.MODEL_PATH,
            "aprobado_produccion": True,
            "created_at": now - timedelta(days=90),
        },
    ]

    if not solo_produccion:
        modelos_data.extend(
            [
                {
                    "key": "yolo_v8s",
                    "nombre": "YOLOv8s-DentalCaries-HiRes",
                    "version": "2.0.1",
                    "tipo": "YOLO",
                    "f1_score": 0.948,
                    "precision_score": 0.957,
                    "recall_score": 0.939,
                    "ruta_archivo": "models/staging/yolov8s_dental_caries_v2.0.1.pt",
                    "aprobado_produccion": False,
                    "created_at": now - timedelta(days=20),
                },
                {
                    "key": "svm_hog",
                    "nombre": "SVM-DentalClassifier-HOG",
                    "version": "0.9.4",
                    "tipo": "SVM",
                    "f1_score": 0.812,
                    "precision_score": 0.835,
                    "recall_score": 0.791,
                    "ruta_archivo": "models/baseline/svm_hog_texture_v0.9.4.joblib",
                    "aprobado_produccion": False,
                    "created_at": now - timedelta(days=150),
                },
                {
                    "key": "rf_texture",
                    "nombre": "RandomForest-Dental-Texture",
                    "version": "1.0.0",
                    "tipo": "RANDOM_FOREST",
                    "f1_score": 0.837,
                    "precision_score": 0.849,
                    "recall_score": 0.826,
                    "ruta_archivo": "models/baseline/rf_lbp_texture_v1.0.0.joblib",
                    "aprobado_produccion": False,
                    "created_at": now - timedelta(days=140),
                },
                {
                    "key": "mobilenet_v3",
                    "nombre": "MobileNetV3-Intraoral-Screening",
                    "version": "1.1.0",
                    "tipo": "MOBILENET",
                    "f1_score": 0.865,
                    "precision_score": 0.880,
                    "recall_score": 0.851,
                    "ruta_archivo": "models/mobile/mobilenetv3_intraoral_v1.1.0.onnx",
                    "aprobado_produccion": False,
                    "created_at": now - timedelta(days=60),
                },
            ]
        )

    result = {}
    for data in modelos_data:
        mid = gen_uuid("modelo", f"{data['nombre']}:{data['version']}")
        obj = db.query(models.ModeloMLORM).filter_by(id=mid).first()
        if not obj:
            obj = models.ModeloMLORM(
                id=mid,
                nombre=data["nombre"],
                version=data["version"],
                tipo=data["tipo"],
                f1_score=data["f1_score"],
                precision_score=data["precision_score"],
                recall_score=data["recall_score"],
                ruta_archivo=data["ruta_archivo"],
                aprobado_produccion=data["aprobado_produccion"],
                created_at=data["created_at"],
            )
            db.add(obj)
        else:
            obj.f1_score = data["f1_score"]
            obj.precision_score = data["precision_score"]
            obj.recall_score = data["recall_score"]
            obj.ruta_archivo = data["ruta_archivo"]
            obj.aprobado_produccion = data["aprobado_produccion"]
        result[data["key"]] = obj

    db.commit()
    logger.info("  %d modelos ML listos.", len(result))
    return result


def main() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)-7s | %(message)s",
        datefmt="%H:%M:%S",
    )

    db = SessionLocal()
    try:
        logger.info("=== INICIANDO SEEDER DE CATÁLOGO BASE (PRODUCCIÓN / TESTS) ===")
        seed_odontologos(db)
        seed_modelos_ml(db, solo_produccion=True)
        logger.info("=== SEEDING BASE COMPLETADO EXITOSAMENTE ===")
    except Exception as exc:
        db.rollback()
        logger.error("Error durante el seeding base: %s", exc, exc_info=True)
        sys.exit(1)
    finally:
        db.close()


if __name__ == "__main__":
    main()
