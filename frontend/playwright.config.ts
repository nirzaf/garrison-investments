import { randomBytes } from 'node:crypto';
import { env } from 'node:process';
import { fileURLToPath } from 'node:url';

import { defineConfig } from '@playwright/test';

const hrFixtureKey = env.BROWSER_TEST_HR_ENCRYPTION_KEY ??=
  randomBytes(32).toString('base64').replace(/\+/g, '-').replace(/\//g, '_');
const supportRecoveryFixtureKey = env.BROWSER_TEST_SUPPORT_RECOVERY_KEY ??=
  randomBytes(32).toString('hex');

const previewCommand =
  'npm run preview -- --config e2e/vite.config.ts --host 127.0.0.1 --port 4325 --strictPort';
const frontendCommand =
  env.BROWSER_TEST_PREBUILT === 'true'
    ? previewCommand
    : `npm run build && ${previewCommand}`;
const backendDir = fileURLToPath(new URL('../backend/', import.meta.url));
const fixturePython = env.BROWSER_TEST_PYTHON ?? 'python';

export default defineConfig({
  testDir: './e2e',
  testMatch: '**/*.e2e.ts',
  timeout: 45_000,
  use: {
    baseURL: 'http://127.0.0.1:4325',
    channel: 'chrome',
    trace: 'retain-on-failure'
  },
  webServer: [
    {
      cwd: backendDir,
      env: {
        // Each disposable API run has its own HR vault key.
        HR_ENCRYPTION_KEY: hrFixtureKey,
        SUPPORT_PORTAL_ENABLED: 'true',
        SUPPORT_RECOVERY_KEY: supportRecoveryFixtureKey
      },
      command: `"${fixturePython}" -m tests.browser_fixtures serve --enable-fixture-payroll --enable-fixture-hr-cases`,
      url: 'http://127.0.0.1:8425/health/readiness'
    },
    {
      command: frontendCommand,
      env: { VITE_API_BASE_URL: '/api/v1' },
      url: 'http://127.0.0.1:4325'
    }
  ]
});
