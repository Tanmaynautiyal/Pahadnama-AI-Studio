import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'
import path from 'node:path'

// Backend origin is centralized here; also used by the dev proxy.
const BACKEND_URL = process.env.BACKEND_URL || 'http://127.0.0.1:8000'

export default defineConfig({
  plugins: [react(), tailwindcss()],
  resolve: {
    alias: { '@': path.resolve(import.meta.dirname, './src') },
  },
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
