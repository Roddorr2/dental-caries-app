#!/usr/bin/env node
// @ts-check
/**
 * Orquestador local de Playwright E2E + UI Tests.
 *
 * - Carga automáticamente `../../.env.test` (sin comandos largos en PowerShell).
 * - Si no está en CI (`CI !== 'true'` y `E2E_SKIP_STACK !== '1'`), levanta
 *   automáticamente MinIO (si hace falta), migra/siembra `dental_app_test`,
 *   arranca FastAPI (`uvicorn`) y Frontend (`vite`), ejecuta Playwright y al
 *   finalizar apaga todo limpiamente.
 */

const crypto = require('crypto');
const fs = require('fs');
const path = require('path');
const http = require('http');
const { spawn, spawnSync } = require('child_process');

const E2E_DIR = path.resolve(__dirname, '..');
const REPO_ROOT = path.resolve(E2E_DIR, '../..');
const BACKEND_DIR = path.join(REPO_ROOT, 'backend');
const FRONTEND_DIR = path.join(REPO_ROOT, 'frontend');
const IS_WIN = process.platform === 'win32';

function loadEnvFile(filePath) {
  if (!fs.existsSync(filePath)) return;
  const content = fs.readFileSync(filePath, 'utf8');
  for (const rawLine of content.split(/\r?\n/)) {
    const line = rawLine.trim();
    if (!line || line.startsWith('#')) continue;
    const eqIndex = line.indexOf('=');
    if (eqIndex <= 0) continue;
    const key = line.slice(0, eqIndex).trim();
    const val = line.slice(eqIndex + 1).trim();
    if (!(key in process.env)) {
      process.env[key] = val;
    }
  }
}

function checkHttpOk(url) {
  return new Promise((resolve) => {
    const req = http.get(
      url,
      {
        timeout: 8000,
        headers: { Accept: 'text/html,application/json,*/*' },
      },
      (res) => {
        res.resume();
        resolve(res.statusCode !== undefined && res.statusCode >= 200 && res.statusCode < 500);
      }
    );
    req.on('error', () => resolve(false));
    req.on('timeout', () => {
      req.destroy();
      resolve(false);
    });
  });
}

async function waitForUrl(url, label, timeoutSeconds = 40) {
  for (let i = 0; i < timeoutSeconds; i++) {
    if (await checkHttpOk(url)) return true;
    await new Promise((r) => setTimeout(r, 1000));
  }
  throw new Error(`${label} no respondió en ${url} después de ${timeoutSeconds}s.`);
}

function runSyncOrFail(cmd, args, options = {}) {
  const res = spawnSync(cmd, args, {
    stdio: 'inherit',
    ...options,
  });
  if (res.status !== 0) {
    throw new Error(`Falló comando: ${cmd} ${args.join(' ')} (exit ${res.status})`);
  }
}

function killTree(child) {
  if (!child || !child.pid || child.killed) return;
  if (IS_WIN) {
    spawnSync('taskkill', ['/PID', String(child.pid), '/T', '/F'], { stdio: 'ignore' });
  } else {
    try {
      process.kill(-child.pid, 'SIGTERM');
    } catch {
      try {
        child.kill('SIGTERM');
      } catch {
        // already exited
      }
    }
  }
}

async function main() {
  loadEnvFile(path.join(REPO_ROOT, '.env.test'));

  const rawArgs = process.argv.slice(2);
  const openReportAfter = rawArgs.includes('--open-report');
  const playwrightArgs = rawArgs.filter((arg) => arg !== '--open-report');

  const skipStack = process.env.CI === 'true' || process.env.E2E_SKIP_STACK === '1';

  const backendPort = process.env.TEST_BACKEND_PORT || '8010';
  const frontendPort = process.env.TEST_FRONTEND_PORT || '4173';
  const backendUrl = `http://127.0.0.1:${backendPort}`;
  const frontendUrl = process.env.E2E_BASE_URL || `http://127.0.0.1:${frontendPort}`;
  const s3Endpoint = process.env.AWS_ENDPOINT_URL_S3 || 'http://127.0.0.1:9000';

  const childEnv = {
    ...process.env,
    DATABASE_URL:
      process.env.TEST_DATABASE_URL ||
      process.env.DATABASE_URL ||
      'postgresql+psycopg2://postgres:123456789@127.0.0.1:5432/dental_app_test',
    SECRET_KEY: process.env.SECRET_KEY || crypto.randomBytes(24).toString('hex'),
    MODEL_PATH: process.env.MODEL_PATH || path.join(REPO_ROOT, 'ml', 'models', 'best.pt'),
    DEBUG: process.env.DEBUG || 'False',
    ALLOWED_ORIGINS:
      process.env.ALLOWED_ORIGINS ||
      `http://127.0.0.1:${frontendPort},http://localhost:${frontendPort},http://127.0.0.1:3000,http://localhost:3000`,
    AWS_ENDPOINT_URL_S3: s3Endpoint,
    AWS_REGION: process.env.AWS_REGION || 'us-east-1',
    AWS_ACCESS_KEY_ID: process.env.AWS_ACCESS_KEY_ID || 'minioadmin',
    AWS_SECRET_ACCESS_KEY: process.env.AWS_SECRET_ACCESS_KEY || 'minioadmin',
    IMAGE_STORAGE_BUCKET: process.env.IMAGE_STORAGE_BUCKET || 'images',
    IMAGE_URL_TTL_SECONDS: process.env.IMAGE_URL_TTL_SECONDS || '900',
    VITE_API_URL: `${backendUrl}/api/v1`,
    E2E_BASE_URL: frontendUrl,
  };

  let startedMinio = false;
  let uvicornProc = null;
  let viteProc = null;
  const minioContainerName = 'e2e-auto-minio';

  const cleanup = () => {
    killTree(viteProc);
    killTree(uvicornProc);
    if (startedMinio) {
      spawnSync('docker', ['rm', '-f', minioContainerName], { stdio: 'ignore' });
      startedMinio = false;
    }
  };

  process.on('SIGINT', () => {
    cleanup();
    process.exit(130);
  });
  process.on('SIGTERM', () => {
    cleanup();
    process.exit(143);
  });

  let exitCode = 1;
  try {
    if (!skipStack) {
      console.log('\n[E2E] Preparando stack real (MinIO + PostgreSQL + FastAPI + Vite)...');

      // 1. MinIO S3 local si es endpoint local y aún no está corriendo
      const isLocalS3 =
        s3Endpoint.includes('127.0.0.1') || s3Endpoint.includes('localhost');
      if (isLocalS3 && !(await checkHttpOk(`${s3Endpoint}/minio/health/live`))) {
        console.log('[E2E] Iniciando MinIO S3 temporal en :9000...');
        spawnSync('docker', ['rm', '-f', minioContainerName], { stdio: 'ignore' });
        runSyncOrFail('docker', [
          'run',
          '-d',
          '--name',
          minioContainerName,
          '-p',
          '9000:9000',
          '-e',
          `MINIO_ROOT_USER=${childEnv.AWS_ACCESS_KEY_ID}`,
          '-e',
          `MINIO_ROOT_PASSWORD=${childEnv.AWS_SECRET_ACCESS_KEY}`,
          'cgr.dev/chainguard/minio:latest',
          'server',
          '/tmp/data',
        ]);
        startedMinio = true;
        await waitForUrl(`${s3Endpoint}/minio/health/live`, 'MinIO S3', 30);
      }

      // 2. Migrar BD de pruebas, crear bucket S3, limpiar tablas y sembrar catálogo base
      const pythonBin = IS_WIN
        ? path.join(BACKEND_DIR, '.venv', 'Scripts', 'python.exe')
        : path.join(BACKEND_DIR, '.venv', 'bin', 'python');
      const uvicornBin = IS_WIN
        ? path.join(BACKEND_DIR, '.venv', 'Scripts', 'uvicorn.exe')
        : path.join(BACKEND_DIR, '.venv', 'bin', 'uvicorn');

      console.log('[E2E] Aplicando migraciones Alembic y preparando BD dental_app_test...');
      runSyncOrFail(pythonBin, ['-m', 'alembic', 'upgrade', 'head'], {
        cwd: BACKEND_DIR,
        env: childEnv,
      });

      runSyncOrFail(
        pythonBin,
        [
          '-c',
          [
            'from botocore.exceptions import ClientError',
            'from app.infrastructure.storage.neon_image_storage import NeonImageStorage',
            's = NeonImageStorage()',
            'try:',
            '    s.client.head_bucket(Bucket=s.bucket)',
            'except ClientError:',
            '    s.client.create_bucket(Bucket=s.bucket)',
            "print('[E2E] Bucket S3 listo:', s.bucket)",
          ].join('\n'),
        ],
        { cwd: BACKEND_DIR, env: childEnv }
      );

      runSyncOrFail(
        pythonBin,
        [
          '-c',
          [
            'from sqlalchemy import text',
            'from app.infrastructure.database.connection import SessionLocal',
            "tables = ['auditoria_diagnosticos','auditoria_estudios','rm_cola_revision','rm_estadisticas_modelo','rm_historial_paciente','hallazgos','diagnosticos','inferencias_ia','imagenes_intraorales','estudios_imagenologicos','modelos_ml','odontologos','pacientes']",
            'db = SessionLocal()',
            'for t in tables: db.execute(text(f"TRUNCATE TABLE {t} CASCADE;"))',
            'db.commit()',
            'db.close()',
          ].join('\n'),
        ],
        { cwd: BACKEND_DIR, env: childEnv }
      );

      runSyncOrFail(pythonBin, [path.join('scripts', 'seed_bootstrap.py')], {
        cwd: BACKEND_DIR,
        env: childEnv,
      });

      // 3. Levantar FastAPI (si aún no está arriba en backendPort)
      if (!(await checkHttpOk(`${backendUrl}/health`))) {
        console.log(`[E2E] Levantando FastAPI en ${backendUrl}...`);
        uvicornProc = spawn(
          uvicornBin,
          ['app.main:app', '--host', '127.0.0.1', '--port', backendPort],
          {
            cwd: BACKEND_DIR,
            env: childEnv,
            stdio: 'inherit',
            detached: !IS_WIN,
          }
        );
        await waitForUrl(`${backendUrl}/health`, 'FastAPI backend', 40);
      } else {
        console.log(`[E2E] Reutilizando FastAPI activo en ${backendUrl}.`);
      }

      // 4. Levantar Frontend React (Vite) en frontendPort
      if (!(await checkHttpOk(frontendUrl))) {
        console.log(`[E2E] Levantando Frontend React (Vite) en ${frontendUrl}...`);
        viteProc = spawn(
          IS_WIN ? 'cmd.exe' : 'npx',
          IS_WIN
            ? ['/c', 'npx', 'vite', '--host', '127.0.0.1', '--port', frontendPort, '--strictPort']
            : ['vite', '--host', '127.0.0.1', '--port', frontendPort, '--strictPort'],
          {
            cwd: FRONTEND_DIR,
            env: childEnv,
            stdio: 'inherit',
            detached: !IS_WIN,
          }
        );
        await waitForUrl(frontendUrl, 'Frontend Vite', 40);
      } else {
        console.log(`[E2E] Reutilizando Frontend activo en ${frontendUrl}.`);
      }
    }

    // 5. Ejecutar Playwright
    console.log(`\n[E2E] Ejecutando: playwright test ${playwrightArgs.join(' ')}\n`);
    const pwRes = spawnSync(
      IS_WIN ? 'cmd.exe' : 'npx',
      IS_WIN
        ? ['/c', 'npx', 'playwright', 'test', ...playwrightArgs]
        : ['playwright', 'test', ...playwrightArgs],
      {
        cwd: E2E_DIR,
        env: childEnv,
        stdio: 'inherit',
      }
    );
    exitCode = pwRes.status ?? 1;
  } finally {
    cleanup();
  }

  if (openReportAfter) {
    console.log('\n[E2E] Abriendo reporte HTML de Playwright...');
    spawnSync(
      IS_WIN ? 'cmd.exe' : 'npx',
      IS_WIN ? ['/c', 'npx', 'playwright', 'show-report'] : ['playwright', 'show-report'],
      { cwd: E2E_DIR, stdio: 'inherit' }
    );
  }

  process.exit(exitCode);
}

main().catch((err) => {
  console.error(`\n[E2E ERROR] ${err.message}\n`);
  process.exit(1);
});
