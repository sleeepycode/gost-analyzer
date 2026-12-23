import { fileURLToPath, URL } from 'node:url';
import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

export default defineConfig({
  plugins: [react()],
  resolve: {
    alias: { '@': fileURLToPath(new URL('./src', import.meta.url)) },
  },
  server: {
    port: 3000,
    strictPort: true,
    proxy: {
      '/health': { target: 'http://127.0.0.1:8002', changeOrigin: true },
      '/users': { target: 'http://127.0.0.1:8002', changeOrigin: true },
      '/auth': { target: 'http://127.0.0.1:8002', changeOrigin: true },
      '/projects': { target: 'http://127.0.0.1:8002', changeOrigin: true },
      '/tasks': { target: 'http://127.0.0.1:8002', changeOrigin: true },
      '/storage': { target: 'http://127.0.0.1:8002', changeOrigin: true },
    },
  },
});
