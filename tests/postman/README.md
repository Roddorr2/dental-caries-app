# Postman & Newman — API Quality Gate Suite

Suite automatizada de contrato e integración API para **Dental Caries CDSS** usando Postman Collection v2.1 y **Newman** (con reportes CLI, `htmlextra` y `junit`).

## Estructura
- `collections/dental-cdss-api.postman_collection.json`: 25 requests encadenados en 5 módulos (Health, Pacientes, Estudios + S3, Inferencia IA con polling real, Validación + Auditoría + Métricas).
- `environments/`:
  - `local.postman_environment.json` (`http://127.0.0.1:8000`)
  - `ci.postman_environment.json` (`http://127.0.0.1:8000`)
  - `production.postman_environment.json` (`https://dental-caries-api.onrender.com`, para smoke read-only)
- `fixtures/`:
  - `clinical_caries_sample.jpg`: fotografía clínica intraoral real
  - `invalid_scan.dcm`: archivo inválido para validar rechazo `422`

## Ejecución local
```bash
cd tests/postman
npm install

# Happy Path + contratos completos contra backend local (con PostgreSQL + S3/MinIO activos)
npm run test:local

# Smoke test seguro (solo lectura) contra producción en Render
npm run test:smoke
```

Los reportes se generan automáticamente en `tests/postman/reports/`:
- `newman-report.html` (reporte interactivo `htmlextra`)
- `newman-junit.xml` (estándar JUnit para CI/CD)
