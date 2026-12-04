import { defineConfig, devices } from '@playwright/test';
import { loadEnv } from 'vite';
Object.assign(process.env, loadEnv('playtest', process.cwd(), 'PLAYTEST_'));
export default defineConfig({
  testDir: './e2e',
  workers: 1,
  use: { baseURL: 'http://localhost:5173', trace: 'off', screenshot: 'off' },
  projects: [{ name: 'chromium', use: { ...devices['Desktop Chrome'] } }],
  webServer: { command: 'npm run dev -- --port 5173 --strictPort', url: 'http://localhost:5173', reuseExistingServer: true },
});
