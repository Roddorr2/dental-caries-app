// @ts-check
const { test, expect } = require('@playwright/test');

test.describe('UI & Navegación Clínica (Smoke)', () => {
  test('Navegación principal, estado operativo del backend y estados HTTP 404/403', async ({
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

    // 1. Raíz redirige a /revision (Cola de Revisión Diagnóstica)
    await page.goto('/');
    await expect(page).toHaveURL(/\/revision$/);
    await expect(
      page.getByRole('heading', { name: 'Cola de Revisión Diagnóstica' })
    ).toBeVisible();

    // Backend operativo (/api/v1/estado -> 200, sin falso "Servidor Desconectado")
    await expect(page.getByText('Motor CDSS: Operativo')).toBeVisible({ timeout: 15_000 });
    await expect(page.getByText('Servidor Desconectado')).toHaveCount(0);

    // 2. Navegar a Pacientes desde barra lateral
    await page.getByRole('link', { name: 'Pacientes' }).click();
    await expect(page).toHaveURL(/\/pacientes$/);
    await expect(page.getByRole('heading', { name: 'Gestión de Pacientes' })).toBeVisible();
    await expect(
      page.getByRole('searchbox', { name: /Buscar pacientes/i })
    ).toBeVisible();

    // 3. Navegar a Estudios Fotográficos
    await page.getByRole('link', { name: 'Estudios Fotográficos' }).click();
    await expect(page).toHaveURL(/\/estudios$/);
    await expect(
      page.getByRole('heading', { name: 'Estudios Fotográficos Intraorales' })
    ).toBeVisible();

    // 4. Navegar a Auditoría del Modelo CDSS (métricas dinámicas)
    await page.getByRole('link', { name: 'Auditoría del Modelo CDSS' }).click();
    await expect(page).toHaveURL(/\/admin\/auditoria-modelo$/);
    await expect(page.getByText('Métricas Globales del Sistema CDSS')).toBeVisible({
      timeout: 15_000,
    });

    // 5. Página 404 clínica en ruta inexistente
    await page.goto('/ruta-inexistente-ui-test');
    await expect(page.getByRole('heading', { name: 'Página no encontrada' })).toBeVisible();
    await page.getByRole('button', { name: 'Ir a Cola de Revisión' }).click();
    await expect(page).toHaveURL(/\/revision$/);

    // 6. Página 403 clínica
    await page.goto('/403');
    await expect(page.getByRole('heading', { name: 'Acceso restringido' })).toBeVisible();

    expect(serverErrors, `Errores 5xx: ${serverErrors.join('; ')}`).toEqual([]);
    expect(pageErrors, `Excepciones JS: ${pageErrors.join('; ')}`).toEqual([]);
  });

  test('Validación de formulario de registro de paciente muestra alertas accesibles', async ({
    page,
  }) => {
    await page.goto('/pacientes');
    await page.getByRole('button', { name: 'Registrar Paciente' }).first().click();

    const modalForm = page.locator('form').filter({ hasText: 'DNI (8 dígitos)' });
    await expect(modalForm).toBeVisible();

    // Enviar vacío debe mostrar alertas de validación sin llamar a API con 500
    await modalForm.getByRole('button', { name: 'Registrar Paciente' }).click();
    await expect(
      modalForm.getByText('El DNI debe tener exactamente 8 dígitos numéricos.')
    ).toBeVisible();
    await expect(modalForm.getByText('El nombre es obligatorio.')).toBeVisible();
    await expect(modalForm.getByText('Ingrese un correo electrónico válido.')).toBeVisible();
  });
});
