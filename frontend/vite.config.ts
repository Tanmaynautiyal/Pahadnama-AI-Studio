import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// Backend origin is centralized here; also used by the dev proxy.
const BACKEND_URL = 'http://127.0.0.1:8000'

export default defineConfig({
  plugins: [react()],
  server: {
    proxy: {
      // Frontend calls fetch('/api/v1/...') — forwarded to FastAPI in dev.
      '/api': {
        target: BACKEND_URL,
        changeOrigin: true,
      },
    },
  },
})
