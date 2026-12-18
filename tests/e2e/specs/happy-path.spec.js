// @ts-check
const path = require('path');
const { test, expect } = require('@playwright/test');

const CLINICAL_IMAGE_FIXTURE = path.resolve(
  __dirname,
  '../fixtures/clinical_caries_sample.jpg'
);

/**
 * Verifica que un <img> realmente haya descargado y renderizado la imagen
 * desde la URL firmada S3 (sin error 404/403/CORS).
 */
async function expectImageLoadedFromSignedUrl(imgLocator) {
  await expect(imgLocator).toBeVisible({ timeout: 20_000 });
  await expect
    .poll(
      async () =>
        imgLocator.evaluate((el) => {
          const img = /** @type {HTMLImageElement} */ (el);
          const src = img.currentSrc || img.src || '';
          return img.complete && img.naturalWidth > 0 && /^https?:\/\//.test(src);
        }),
      {
        timeout: 20_000,
        message:
          'La imagen firmada debe cargar completamente (naturalWidth > 0 y URL HTTP/HTTPS)',
      }
    )
    .toBe(true);
}

test('Happy Path E2E: paciente -> estudio -> foto S3 -> análisis IA -> diagnóstico -> validación', async ({
  page,
}) => {
  const serverErrors = [];
  const pageErrors = [];

  page.on('response', (response) => {
    if (response.status() >= 500) {
      serverErrors.push(`${response.status()} ${response.request().method()} ${response.url()}`);
    }
  });
  page.on('pageerror', (err) => {
    pageErrors.push(err.message);
  });

  const dni = String(Math.floor(10000000 + Math.random() * 89999999));
  const nombres = 'Camila Andrea';
  const apellidos = 'Vargas Molina';
  const email = `e2e.${dni}@clinica.pe`;
  const notasValidacion =
    'Validación E2E Playwright: caries coronal confirmada en molar inferior; se indica restauración.';

  // 1. Abrir directorio de pacientes y comprobar conexión real del backend (/api/v1/estado)
  await page.goto('/pacientes');
  await expect(page.getByRole('heading', { name: 'Gestión de Pacientes' })).toBeVisible();
  await expect(page.getByText('Servidor Desconectado')).toHaveCount(0);

  // Registrar paciente válido desde el modal
  await page.getByRole('button', { name: 'Registrar Paciente' }).first().click();
  const modalPaciente = page.locator('form').filter({ hasText: 'DNI (8 dígitos)' });
  await expect(modalPaciente).toBeVisible();

  await modalPaciente.getByLabel(/DNI \(8 dígitos\)/i).fill(dni);
  await modalPaciente.getByLabel(/Sexo Biológico/i).selectOption('F');
  await modalPaciente.getByLabel(/Nombres/i).fill(nombres);
  await modalPaciente.getByLabel(/Apellidos/i).fill(apellidos);
  await modalPaciente.getByLabel(/Fecha de Nacimiento/i).fill('1995-09-12');
  await modalPaciente.getByLabel(/Teléfono de Contacto/i).fill('987654321');
  await modalPaciente.getByLabel(/Correo Electrónico/i).fill(email);

  await modalPaciente.getByRole('button', { name: 'Registrar Paciente' }).click();
  await expect(page.getByText(dni).first()).toBeVisible({ timeout: 15_000 });

  // 2. Crear estudio en estado PENDIENTE
  await page.goto('/estudios/nuevo');
  await expect(
    page.getByRole('heading', { name: 'Crear Nuevo Estudio Imagenológico' })
  ).toBeVisible();

  const pacienteSelect = page.getByLabel(/Paciente Clínico/i);
  const matchingOption = pacienteSelect.locator('option', { hasText: dni });
  await expect(matchingOption).toHaveCount(1);
  const pacienteValue = await matchingOption.getAttribute('value');
  expect(pacienteValue).toBeTruthy();
  await pacienteSelect.selectOption(/** @type {string} */ (pacienteValue));

  await page.getByLabel(/Tipo de Examen Fotográfico/i).selectOption('OCLUSAL_MANDIBULAR');
  await page.getByLabel(/Región Examinada/i).fill('Sector posterior mandibular');
  await page.getByLabel(/Observaciones Clínicas/i).fill('Flujo E2E automatizado Playwright');

  await page.getByRole('button', { name: 'Continuar a Carga de Fotografías' }).click();
  await expect(page).toHaveURL(/\/estudios\/[0-9a-f-]{36}\/subir-imagen$/i);

  // 3 y 4. Subir fotografía clínica JPG real y verificar carga desde URL firmada S3
  await page.locator('input[type="file"]').setInputFiles(CLINICAL_IMAGE_FIXTURE);
  await expect(page.getByText(/Archivo verificado/i)).toBeVisible({ timeout: 15_000 });

  await page.getByRole('button', { name: 'Registrar Imagen en Estudio' }).click();
  await expect(
    page.getByText('Fotografía intraoral registrada correctamente.').first()
  ).toBeVisible({ timeout: 20_000 });

  const uploadedThumb = page
    .locator('img[alt^="Fotografía intraoral OCLUSAL_MANDIBULAR"]')
    .first();
  await expectImageLoadedFromSignedUrl(uploadedThumb);

  // 5. Solicitar análisis IA (CDSS real con YOLOv8n)
  const analizarBtn = page.getByRole('button', { name: 'Analizar con CDSS' });
  await expect(analizarBtn).toBeVisible();
  await analizarBtn.click();

  await expect(page).toHaveURL(/\/estudios\/[0-9a-f-]{36}\?inferencia_id=[0-9a-f-]{36}/i);

  // Verificar miniatura en EstudioDetail cargada desde URL firmada
  const detailImg = page
    .locator('img[alt^="Fotografía intraoral OCLUSAL_MANDIBULAR"]')
    .first();
  await expectImageLoadedFromSignedUrl(detailImg);

  // Esperar finalización real del pipeline YOLOv8n en CPU
  const revisarBtn = page.getByRole('button', { name: 'Revisar Diagnóstico' });
  await expect(revisarBtn).toBeVisible({ timeout: 180_000 });
  await expect(page.getByText(/Análisis finalizado/i)).toBeVisible();

  // 6. Abrir diagnóstico sugerido, confirmar imagen firmada y bounding boxes SVG
  await revisarBtn.click();
  await expect(page).toHaveURL(/\/diagnosticos\/[0-9a-f-]{36}$/i);
  await expect(page.getByText('Diagnóstico Asistido por IA')).toBeVisible();

  const viewerImg = page.locator('img[alt="Fotografía Intraoral del Estudio"]');
  await expectImageLoadedFromSignedUrl(viewerImg);
  await expect(page.getByText('Fotografía clínica no disponible')).toHaveCount(0);

  // Confirmar al menos un hallazgo con bounding box SVG dibujado
  const bboxRects = page.locator('svg rect');
  await expect(bboxRects.first()).toBeVisible({ timeout: 15_000 });
  expect(await bboxRects.count()).toBeGreaterThanOrEqual(1);

  // 7. Validar diagnóstico como odontólogo autorizado
  await page.getByRole('button', { name: 'Validar Diagnóstico' }).click();

  const validarForm = page.locator('form').filter({ hasText: 'Odontólogo Responsable de la Firma' });
  await expect(validarForm).toBeVisible();

  const odontologoSelect = validarForm.locator('select');
  await expect(odontologoSelect).toBeVisible({ timeout: 10_000 });
  await expect
    .poll(async () => odontologoSelect.locator('option').count())
    .toBeGreaterThan(0);

  await validarForm.getByLabel(/Notas Clínicas de Validación/i).fill(notasValidacion);
  await validarForm.getByRole('button', { name: 'Confirmar Validación Clínica' }).click();

  // 8. Confirmar estado VALIDADO, notas persistidas y ausencia de acciones pendientes
  await expect(page.getByText('Validado Clínicamente')).toBeVisible({ timeout: 15_000 });
  await expect(page.getByText(notasValidacion)).toBeVisible();
  await expect(page.getByRole('button', { name: 'Validar Diagnóstico' })).toHaveCount(0);

  // Confirmar métricas dinámicas en vivo (auditoría + operación)
  await page.goto('/admin/auditoria-modelo');
  await expect(page.getByText('Métricas Globales del Sistema CDSS')).toBeVisible({
    timeout: 15_000,
  });

  // Garantía estricta: cero errores HTTP 5xx y cero excepciones JS no controladas
  expect(serverErrors, `Errores 5xx detectados: ${serverErrors.join('; ')}`).toEqual([]);
  expect(pageErrors, `Errores de consola/JS detectados: ${pageErrors.join('; ')}`).toEqual([]);
});
