import { defineConfig, devices } from '@playwright/test'

const python = process.env.PYTHON ?? 'python'
export default defineConfig({
  testDir: 'e2e',
  fullyParallel: true,
  workers: 3,
  reporter: 'list',
  use: { baseURL: 'http://localhost:4173', trace: 'retain-on-failure', launchOptions: { executablePath: process.env.CHROMIUM_PATH }, timezoneId: 'America/New_York' },
  projects: [
    { name: 'desktop', use: { ...devices['Desktop Chrome'], viewport: { width: 1280, height: 900 } } },
    { name: 'phone', use: { ...devices['Pixel 7'] } },
  ],
  webServer: [
    {
      command: `rm -f var/e2e.db && ${python} -m uvicorn app.main:app --port 8010`,
      cwd: '../backend',
      env: { DATABASE_URL: 'sqlite:///var/e2e.db', AUDIO_DIR: 'var/e2e-audio', GOOGLE_MAPS_SERVER_KEY: '', GOOGLE_MAPS_BROWSER_KEY: '' },
      url: 'http://localhost:8010/api/health',
    },
    { command: 'npm run build && npx vite preview --port 4173 --strictPort', env: { API_URL: 'http://localhost:8010' }, url: 'http://localhost:4173' },
  ],
})
