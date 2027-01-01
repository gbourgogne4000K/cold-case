/// <reference types="vitest/config" />
import { cpSync } from 'node:fs'
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vitest/config'

// L'interface est servie par FastAPI depuis dist, sur la même origine que l'API. Aucune ressource distante :
// polices, tables de caractères et décodeurs de PDF.js sont copiés à côté de l'application.
const ressourcesPdf = { name: 'ressources-pdfjs', apply: 'build' as const, closeBundle() { for (const d of ['cmaps', 'standard_fonts', 'wasm', 'iccs']) cpSync(`node_modules/pdfjs-dist/${d}`, `dist/pdfjs/${d}`, { recursive: true }) } }

export default defineConfig({
  plugins: [react(), ressourcesPdf],
  build: { outDir: 'dist', emptyOutDir: true, sourcemap: false, assetsInlineLimit: 0, chunkSizeWarningLimit: 900 },
  server: { host: '127.0.0.1', port: 5173, proxy: { '/api': 'http://127.0.0.1:8730' } },
  test: { include: ['src/**/*.test.{ts,tsx}'], environment: 'node' },
})
