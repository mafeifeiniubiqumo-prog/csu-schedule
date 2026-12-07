import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'
import { VitePWA } from 'vite-plugin-pwa'

// 开发时 /api 反代到本地后端；生产用 Nginx 把 /api 指到后端即可
export default defineConfig({
  plugins: [
    vue(),
    VitePWA({
      registerType: 'autoUpdate',
      manifest: {
        name: '中南课表',
        short_name: '课表',
        description: '中南大学课表',
        theme_color: '#0b6bcb',
        background_color: '#ffffff',
        display: 'standalone',
        start_url: '/',
        icons: [
          { src: 'icon.svg', sizes: 'any', type: 'image/svg+xml', purpose: 'any' }
        ]
      },
      workbox: {
        globPatterns: ['**/*.{js,css,html,svg}'],
        navigateFallback: '/index.html',
        // 推送接收逻辑单独放 public/push-sw.js，挂进生成的 SW
        importScripts: ['push-sw.js'],
        runtimeCaching: [
          {
            urlPattern: /\/api\/schedule/,
            handler: 'NetworkFirst',
            options: { cacheName: 'schedule', networkTimeoutSeconds: 5 }
          }
        ]
      }
    })
  ],
  server: {
    proxy: {
      '/api': {
        target: process.env.VITE_API_TARGET || 'http://127.0.0.1:8015',
        changeOrigin: true,
        rewrite: (p) => p.replace(/^\/api/, '')
      }
    }
  },
  // vite preview 不走 server.proxy，这里单独配一份（本地验收用）
  preview: {
    proxy: {
      '/api': {
        target: process.env.VITE_API_TARGET || 'http://127.0.0.1:8015',
        changeOrigin: true,
        rewrite: (p) => p.replace(/^\/api/, '')
      }
    }
  }
})
