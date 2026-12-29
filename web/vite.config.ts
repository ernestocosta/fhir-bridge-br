import react from '@vitejs/plugin-react'
import { defineConfig } from 'vitest/config'

const api = process.env.API_URL ?? 'http://localhost:8090'

export default defineConfig({
  plugins: [react()],
  server: { port: 5173, proxy: { '/api': api, '/fhir': api, '/docs': api, '/openapi.json': api } },
  preview: { proxy: { '/api': api, '/fhir': api, '/docs': api, '/openapi.json': api } },
  // fontes em arquivo próprio: a CSP não libera data: para fontes
  build: { assetsInlineLimit: 0 },
  test: { environment: 'jsdom' },
})
