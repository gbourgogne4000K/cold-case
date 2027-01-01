/// <reference types="vitest/config" />
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vitest/config'

// L'interface est servie par FastAPI depuis dist, sur la même origine que l'API. Aucune ressource distante.
export default defineConfig({
  plugins: [react()],
  build: { outDir: 'dist', emptyOutDir: true, sourcemap: false, assetsInlineLimit: 0, chunkSizeWarningLimit: 900 },
  server: { host: '127.0.0.1', port: 5173, proxy: { '/api': 'http://127.0.0.1:8730' } },
  test: { include: ['src/**/*.test.{ts,tsx}'], environment: 'node' },
})
