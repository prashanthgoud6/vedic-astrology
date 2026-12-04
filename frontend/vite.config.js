import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// Requests to /api/... are forwarded to the Python backend, so the browser
// only ever talks to one address and no cross-origin setup is needed.
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      '/api': {
        target: 'http://127.0.0.1:8001',
        rewrite: (path) => path.replace(/^\/api/, ''),
      },
    },
  },
})
