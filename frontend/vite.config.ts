import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

if (process.env.VERCEL) {
  let valid = false;
  try {
    const api = new URL(process.env.VITE_API_URL || '');
    valid = api.protocol === 'https:' && !api.username && !api.password
      && !api.search && !api.hash && api.pathname.replace(/\/$/, '') === '/api/v1';
  } catch { /* Le message de configuration ci-dessous ne publie aucun secret. */ }
  if (!valid) throw new Error('Configurez VITE_API_URL=https://votre-projet-api.vercel.app/api/v1 dans les variables du projet frontend Vercel.');
}

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    strictPort: true,
    proxy: { '/api': { target: process.env.API_PROXY_TARGET || 'http://127.0.0.1:8000', changeOrigin: true } },
  },
});
