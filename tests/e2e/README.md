# Playwright E2E — Happy Path Clínico Completo

Suite End-to-End con **Playwright** ejecutada contra el stack real completo (**React + FastAPI + PostgreSQL + S3/MinIO + YOLOv8n**, sin mocks).

## Escenario verificado (`specs/happy-path.spec.js`)
1. Verificar estado operativo del backend desde la UI (`/api/v1/estado`, sin falso "Servidor Desconectado").
2. Registrar paciente válido desde `/pacientes`.
3. Crear estudio en estado `PENDIENTE` desde `/estudios/nuevo`.
4. Subir fotografía clínica JPG real (`fixtures/clinical_caries_sample.jpg`) y verificar carga visual real (`naturalWidth > 0`) desde la URL firmada S3.
5. Solicitar análisis IA (`Analizar con CDSS`) y esperar finalización real del worker YOLOv8n (`best.pt`).
6. Abrir diagnóstico sugerido, verificar imagen firmada cargada y bounding boxes SVG renderizados.
7. Validar diagnóstico como odontólogo colegiado autorizado y confirmar transición a `VALIDADO`.
8. Verificar métricas dinámicas y auditoría en `/admin/auditoria-modelo` con **cero respuestas HTTP 5xx** en toda la sesión.

## Ejecución local
```bash
cd tests/e2e
npm install
npx playwright install chromium

# Con backend (puerto 8000) y frontend (puerto 4173 o 3000) corriendo:
E2E_BASE_URL=http://127.0.0.1:3000 npm test
```
