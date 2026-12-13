import tailwindcss from '@tailwindcss/vite'
import react from '@vitejs/plugin-react'
import { defineConfig, loadEnv } from 'vite'

// https://vite.dev/config/
export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), '')
  // In development, the dev server proxies API calls to the backend so the
  // browser talks to a single origin and CORS is not involved.
  const backendUrl = env.VITE_DEV_PROXY_TARGET || 'http://localhost:8000'

  return {
    plugins: [react(), tailwindcss()],
    server: {
      port: 5173,
      proxy: {
        '/health': backendUrl,
        '/ready': backendUrl,
        '/api': backendUrl,
      },
    },
  }
})
