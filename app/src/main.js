import { createApp } from 'vue'
import App from './App.vue'
import './style.css'
// 把同源抓取脚本打进包，InAppBrowser 里用 executeScript 注入
import campusSource from './core/campus.js?raw'

window.__CSU_LOCAL_SOURCE__ = campusSource

createApp(App).mount('#app')

if ('serviceWorker' in navigator) {
  // vite-plugin-pwa 会自动注册；这里只兜底提示刷新
  navigator.serviceWorker.addEventListener('controllerchange', () => {
    console.log('[pwa] 新版本已就绪')
  })
}
