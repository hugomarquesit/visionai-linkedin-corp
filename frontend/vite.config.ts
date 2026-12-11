import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';
import { fileURLToPath, URL } from 'node:url';

// O build vai para static/app e é servido pelo FastAPI em /app (ver main.py).
export default defineConfig({
  plugins: [react()],
  base: '/app/',
  resolve: {
    alias: { '@': fileURLToPath(new URL('./src', import.meta.url)) },
  },
  server: {
    // Dev: http://localhost:5173/app/ com a API encaminhada para o backend local.
    proxy: { '/api': 'http://localhost:8000' },
  },
  build: {
    outDir: '../static/app',
    emptyOutDir: true,
    sourcemap: false,
  },
});
