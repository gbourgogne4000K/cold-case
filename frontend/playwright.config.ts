import { existsSync } from 'node:fs'
import { homedir } from 'node:os'
import { defineConfig } from '@playwright/test'

const local = `${homedir()}/.cache/ms-playwright/chromium_headless_shell-1148/chrome-linux/headless_shell`
const executablePath = process.env.CC_CHROMIUM ?? (existsSync(local) ? local : undefined)

// Un seul navigateur à la fois. Le serveur, sa base et ses données sont créés par scripts/e2e.mjs.
export default defineConfig({
  testDir: 'e2e', workers: 1, fullyParallel: false, retries: 0, timeout: 120_000, expect: { timeout: 10_000 }, reporter: [['list']], outputDir: 'test-results',
  use: { baseURL: process.env.CC_URL, viewport: { width: 1280, height: 800 }, locale: 'fr-FR', timezoneId: 'Europe/Paris', trace: 'retain-on-failure', launchOptions: { executablePath, args: ['--disable-dev-shm-usage', '--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'] } },
})
