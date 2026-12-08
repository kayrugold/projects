import tailwindcss from '@tailwindcss/vite';
import react from '@vitejs/plugin-react';
import path from 'path';
import {defineConfig, loadEnv} from 'vite';
import { VitePWA } from 'vite-plugin-pwa';
import { communityPreview } from './community/local.mjs';
import { xyrtaniaStatusPreview } from './community/status.mjs';

export default defineConfig(({mode}) => {
  const env = loadEnv(mode, '.', '');
  return {
    build: { rollupOptions: { input: { main: path.resolve(__dirname, 'index.html'), demo: path.resolve(__dirname, 'demo.html') } } },
    plugins: [
      communityPreview(), xyrtaniaStatusPreview(),
      react(), 
      tailwindcss(),
      VitePWA({
        registerType: 'autoUpdate',
        workbox: {
          navigateFallbackDenylist: [/^\/(?:trucking-shirts|pfg|merch-api)(?:\/|$)/, /\.(?:xml|txt|json)$/i],
          globIgnores: ['pfg/**', 'trucking-shirts/**', 'data/catalog.json', 'data/deals.json', 'sitemap.xml', 'robots.txt'],
        },
        includeAssets: ['favicon.ico', 'apple-touch-icon.png', 'mask-icon.svg'],
        manifest: {
          name: "Andy's Dev Studio",
          short_name: 'Dev Studio',
          description: 'Forged in code, tested on the road.',
          theme_color: '#09090b',
          background_color: '#09090b',
          display: 'standalone',
          icons: [
            {
              src: '/pwa192x192.png',
              sizes: '192x192',
              type: 'image/png',
              purpose: 'any maskable'
            },
            {
              src: '/pwa512x512.png',
              sizes: '512x512',
              type: 'image/png',
              purpose: 'any maskable'
            }
          ]
        }
      })
    ],
    define: {
      'process.env.GEMINI_API_KEY': JSON.stringify(env.GEMINI_API_KEY),
    },
    resolve: {
      alias: {
        '@': path.resolve(__dirname, '.'),
      },
    },
    server: {
      host: '0.0.0.0',
      port: 3000,
      allowedHosts: true,
      // HMR is disabled in AI Studio via DISABLE_HMR env var.
      // Do not modify - file watching is disabled to prevent flickering during agent edits.
      hmr: process.env.DISABLE_HMR !== 'true',
      // Windows edits under /mnt/c do not reliably emit WSL file events.
      watch: process.env.WSL_DISTRO_NAME ? { usePolling: true, interval: 500 } : undefined,
    },
  };
});
