"""
test_happy_path_api.py
======================
Prueba de integración API E2E contra PostgreSQL real + almacenamiento S3 privado
obligatorio (`NeonImageStorage`) + modelo YOLOv8n (`best.pt`).

Flujo verificado (Happy Path clínico completo):
1. Registrar paciente válido (`201`)
2. Crear estudio en `PENDIENTE` (`201`)
3. Rechazar archivo con formato inválido (`422`, sin `500`)
4. Subir fotografía JPG real (`201`), confirmar SHA-256, persistencia y descarga HTTP `200` desde URL firmada
5. Solicitar análisis IA (`202`), confirmar ejecución del worker y descarga desde S3 (`COMPLETADO`)
6. Consultar diagnóstico sugerido (`200`, `SUGERIDO_IA`) y presencia en cola de revisión
7. Validar diagnóstico como odontólogo autorizado (`200`)
8. Confirmar estado final `VALIDADO`, salida de cola, auditoría append-only en PostgreSQL y métricas reales (`200`)
"""

import hashlib
from pathlib import Path
from uuid import UUID

from fastapi.testclient import TestClient
import httpx
from sqlalchemy.orm import Session

from app.infrastructure.database.models.auditoria_model import AuditoriaDiagnosticoORM
from app.infrastructure.database.models.estudio_model import ImagenIntraoralORM

REPO_ROOT = Path(__file__).resolve().parents[3]
SAMPLE_CLINICAL_IMAGE = REPO_ROOT / "frontend" / "public" / "samples" / "sample_case_1.jpg"


def test_happy_path_clinico_completo(api_client: TestClient, db_session: Session):
    assert SAMPLE_CLINICAL_IMAGE.is_file(), (
        f"Imagen clínica de prueba no encontrada en {SAMPLE_CLINICAL_IMAGE}"
    )
    image_bytes = SAMPLE_CLINICAL_IMAGE.read_bytes()
    expected_sha256 = hashlib.sha256(image_bytes).hexdigest()

    # 0. Health checks (raíz para Render + alias /api/v1/estado para frontend)
    res_health = api_client.get("/health")
    assert res_health.status_code == 200
    assert res_health.json()["status"] == "ok"

    res_estado = api_client.get("/api/v1/estado")
    assert res_estado.status_code == 200
    assert res_estado.json()["status"] == "ok"

    # 1. Registrar paciente válido
    res_paciente = api_client.post(
        "/api/v1/pacientes/",
        json={
            "dni": "74125896",
            "nombres": "Lucía Fernanda",
            "apellidos": "Quispe Navarro",
            "fecha_nacimiento": "1996-05-14",
            "sexo": "F",
            "telefono": "987654321",
            "email": "lucia.quispe@clinica.pe",
        },
    )
    assert res_paciente.status_code == 201, res_paciente.text
    paciente_id = res_paciente.json()["id"]

    res_get_paciente = api_client.get(f"/api/v1/pacientes/{paciente_id}")
    assert res_get_paciente.status_code == 200
    assert res_get_paciente.json()["dni"] == "74125896"
    assert res_get_paciente.json()["estado"] == "ACTIVO"

    # 2. Crear estudio en PENDIENTE
    res_estudio = api_client.post(
        "/api/v1/estudios/",
        json={
            "paciente_id": paciente_id,
            "tipo_examen": "OCLUSAL_MANDIBULAR",
            "region_examinada": "Arcada inferior posterior",
            "observaciones": "Prueba de integración Happy Path",
        },
    )
    assert res_estudio.status_code == 201, res_estudio.text
    estudio_id = res_estudio.json()["id"]

    res_get_estudio_inicial = api_client.get(f"/api/v1/estudios/{estudio_id}")
    assert res_get_estudio_inicial.status_code == 200
    assert res_get_estudio_inicial.json()["estado_procesamiento"] == "PENDIENTE"
    assert res_get_estudio_inicial.json()["imagenes"] == []

    # 2b. Formato inválido debe devolver 422 (nunca 500) y no persistir nada
    res_invalid = api_client.post(
        f"/api/v1/estudios/{estudio_id}/imagenes",
        files={"file": ("radiografia.dcm", b"not-a-valid-image", "application/dicom")},
        data={
            "tipo_vista": "OCLUSAL_MANDIBULAR",
            "calidad_suficiente": "true",
        },
    )
    assert res_invalid.status_code == 422, res_invalid.text
    assert db_session.query(ImagenIntraoralORM).count() == 0

    # 3. Subir fotografía JPG real
    res_upload = api_client.post(
        f"/api/v1/estudios/{estudio_id}/imagenes",
        files={"file": ("sample_case_1.jpg", image_bytes, "image/jpeg")},
        data={
            "tipo_vista": "OCLUSAL_MANDIBULAR",
            "calidad_suficiente": "true",
        },
    )
    assert res_upload.status_code == 201, res_upload.text
    imagen_data = res_upload.json()

    # 4. Confirmar SHA-256, persistencia en PostgreSQL y acceso real a URL firmada
    assert imagen_data["hash_sha256"] == expected_sha256
    assert imagen_data["formato"] == "JPG"
    assert imagen_data["nombre_archivo"] == "sample_case_1.jpg"
    assert imagen_data["url"].startswith("http")

    signed_download = httpx.get(imagen_data["url"], timeout=15.0)
    assert signed_download.status_code == 200
    assert hashlib.sha256(signed_download.content).hexdigest() == expected_sha256

    res_estudio_con_img = api_client.get(f"/api/v1/estudios/{estudio_id}")
    assert res_estudio_con_img.status_code == 200
    imagenes_estudio = res_estudio_con_img.json()["imagenes"]
    assert len(imagenes_estudio) == 1
    assert imagenes_estudio[0]["hash_sha256"] == expected_sha256
    assert imagenes_estudio[0]["url"].startswith("http")

    # 5. Solicitar análisis IA (BackgroundTask corre real con descarga S3 + YOLOv8n)
    res_analisis = api_client.post(f"/api/v1/estudios/{estudio_id}/analisis")
    assert res_analisis.status_code == 202, res_analisis.text
    inferencia_id = res_analisis.json()["inferencia_id"]

    res_inferencia = api_client.get(f"/api/v1/inferencias/{inferencia_id}")
    assert res_inferencia.status_code == 200, res_inferencia.text
    inferencia_data = res_inferencia.json()
    assert inferencia_data["estado"] == "COMPLETADO", (
        f"La inferencia no completó correctamente: {inferencia_data}"
    )
    assert inferencia_data["tiempo_ms"] is not None and inferencia_data["tiempo_ms"] > 0

    res_estudio_proc = api_client.get(f"/api/v1/estudios/{estudio_id}")
    assert res_estudio_proc.status_code == 200
    assert res_estudio_proc.json()["estado_procesamiento"] == "PROCESADO"

    # 6. Consultar el diagnóstico sugerido y verificar presencia en cola de revisión
    res_ultimo_diag = api_client.get(f"/api/v1/diagnosticos/estudio/{estudio_id}/ultimo")
    assert res_ultimo_diag.status_code == 200, res_ultimo_diag.text
    diagnostico_id = res_ultimo_diag.json()["id"]

    res_diag = api_client.get(f"/api/v1/diagnosticos/{diagnostico_id}")
    assert res_diag.status_code == 200, res_diag.text
    diag_data = res_diag.json()
    assert diag_data["estado"] == "SUGERIDO_IA"
    assert len(diag_data["hallazgos"]) >= 1

    res_cola = api_client.get("/api/v1/diagnosticos/pendientes")
    assert res_cola.status_code == 200
    ids_en_cola = {item["diagnostico_id"] for item in res_cola.json()}
    assert diagnostico_id in ids_en_cola

    # 7. Validar diagnóstico como odontólogo colegiado autorizado
    res_odontologos = api_client.get("/api/v1/diagnosticos/odontologos")
    assert res_odontologos.status_code == 200
    odontologos = res_odontologos.json()
    assert len(odontologos) >= 1
    odontologo_autorizado = next(o for o in odontologos if o["autorizado_validar"])

    notas_clinicas = (
        "Validado en prueba de integración: se confirma lesión cariosa activa en pieza posterior."
    )
    res_validar = api_client.post(
        f"/api/v1/diagnosticos/{diagnostico_id}/validar",
        json={
            "odontologo_id": odontologo_autorizado["id"],
            "notas": notas_clinicas,
        },
    )
    assert res_validar.status_code == 200, res_validar.text

    # 8. Confirmar VALIDADO, salida de cola, auditoría append-only en PostgreSQL y métricas
    res_diag_final = api_client.get(f"/api/v1/diagnosticos/{diagnostico_id}")
    assert res_diag_final.status_code == 200
    diag_final = res_diag_final.json()
    assert diag_final["estado"] == "VALIDADO"
    assert diag_final["notas_validacion"] == notas_clinicas
    assert diag_final["fecha_validacion"] is not None

    res_cola_final = api_client.get("/api/v1/diagnosticos/pendientes")
    assert res_cola_final.status_code == 200
    assert diagnostico_id not in {item["diagnostico_id"] for item in res_cola_final.json()}

    db_session.expire_all()
    auditorias = (
        db_session.query(AuditoriaDiagnosticoORM)
        .filter(AuditoriaDiagnosticoORM.diagnostico_id == UUID(diagnostico_id))
        .all()
    )
    assert len(auditorias) == 1
    assert auditorias[0].estado_anterior == "SUGERIDO_IA"
    assert auditorias[0].estado_nuevo == "VALIDADO"
    assert str(auditorias[0].odontologo_id) == odontologo_autorizado["id"]
    assert auditorias[0].notas == notas_clinicas

    res_metricas = api_client.get("/api/v1/metricas/sistema")
    assert res_metricas.status_code == 200, res_metricas.text
    metricas = res_metricas.json()
    assert metricas["resumen_clinico"]["pacientes_totales"] == 1
    assert metricas["resumen_clinico"]["estudios_totales"] == 1
    assert metricas["resumen_clinico"]["estudios_procesados"] == 1
    assert metricas["resumen_clinico"]["imagenes_totales"] == 1
    assert metricas["resumen_diagnosticos"]["total_validados"] == 1
    assert metricas["resumen_diagnosticos"]["total_pendientes"] == 0
    assert metricas["rendimiento_ia"]["completadas"] == 1
    assert metricas["auditoria"]["total_eventos_auditoria"] >= 1
