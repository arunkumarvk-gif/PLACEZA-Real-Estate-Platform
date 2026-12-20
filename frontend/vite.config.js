import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// Configure Vite dev server and proxy /api calls cleanly to FastAPI backend
export default defineConfig({
  plugins: [react()],
  server: {
    host: '127.0.0.1',
    port: 5173,
    proxy: {
      '/api': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true,
      },
    },
  },
})
