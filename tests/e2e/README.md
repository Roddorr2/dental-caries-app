# Playwright E2E & UI Tests — Dental Caries CDSS

Suite automatizada con **Playwright** sobre el stack real completo (**React + FastAPI + PostgreSQL + S3/MinIO + YOLOv8n**, cero mocks).

El script `scripts/run-e2e.js` carga automáticamente `../../.env.test`, levanta MinIO/FastAPI/Vite si no están corriendo, migra y siembra `dental_app_test`, ejecuta Playwright, genera los reportes y apaga todo limpiamente al terminar.

## Scripts disponibles (`cd tests/e2e`)

| Comando | Qué ejecuta |
| --- | --- |
| `npm test` | Suite completa (Happy Path E2E + UI Smoke) en headless + genera reportes |
| `npm run test:headed` | Suite completa viendo Chromium en vivo |
| `npm run test:ui` | Abre **Playwright UI Mode** interactivo con todo el stack real levantado |
| `npm run test:e2e` | Solo Happy Path clínico completo (`specs/happy-path.spec.js`) |
| `npm run test:e2e:headed` | Solo Happy Path viendo Chromium en vivo |
| `npm run test:ui-spec` | Solo tests rápidos de UI, navegación, formularios y 404/403 (`specs/ui-smoke.spec.js`) |
| `npm run test:ui-spec:headed` | Solo tests de UI viendo Chromium en vivo |
| `npm run test:report` | Ejecuta toda la suite y abre automáticamente el reporte HTML |
| `npm run report` | Abre el último reporte HTML (`playwright-report/`) |
| `npm run test:ci` | Ejecuta `playwright test` directo (para GitHub Actions donde el stack ya está levantado) |

## Reportes generados
- **HTML interactivo:** `tests/e2e/playwright-report/index.html`
- **JUnit XML:** `tests/e2e/test-results/playwright-junit.xml`
- **JSON:** `tests/e2e/test-results/playwright-results.json`
- **Capturas, video y trace:** `tests/e2e/test-results/` (automático ante cualquier fallo)
