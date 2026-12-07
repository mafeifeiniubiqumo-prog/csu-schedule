// 复现：功能页上方切到专注时，底部任务栏位置/尺寸是否异常
import { chromium } from 'file:///C:/Users/张/.workbuddy/binaries/node/versions/22.22.2-6/node_modules/playwright/index.mjs'
import fs from 'node:fs'
import path from 'node:path'

const DIST = path.resolve('app/dist')
const MIME = {
  '.html': 'text/html', '.js': 'text/javascript', '.css': 'text/css',
  '.json': 'application/json', '.webmanifest': 'application/manifest+json',
  '.svg': 'image/svg+xml', '.png': 'image/png', '.ico': 'image/x-icon',
}

const browser = await chromium.launch({ channel: 'msedge', headless: true })
const page = await browser.newPage({ viewport: { width: 390, height: 844 }, deviceScaleFactor: 1 })

// 本机快照，让 bootstrap 认为已登录
const SNAPSHOT = {
  savedAt: new Date().toISOString(),
  semester: { current: '2026-2027-1' },
  firstMonday: '2026-09-07',
  courses: [], exams: [], grades: [], levelExams: [],
}

await page.route('http://app.local/**', async (route) => {
  const url = new URL(route.request().url())
  let p = decodeURIComponent(url.pathname)
  if (p === '/' || p === '') p = '/index.html'
  const file = path.join(DIST, p)
  if (!fs.existsSync(file) || !fs.statSync(file).isFile()) {
    await route.fulfill({ status: 404, body: 'not found' })
    return
  }
  const ext = path.extname(file)
  await route.fulfill({
    status: 200,
    contentType: MIME[ext] || 'application/octet-stream',
    body: fs.readFileSync(file),
  })
})

await page.addInitScript((snap) => {
  localStorage.setItem('zn_local_snapshot', JSON.stringify(snap))
  localStorage.setItem('zn_func_tab', 'exam')
}, SNAPSHOT)

const errors = []
page.on('pageerror', (e) => errors.push(String(e)))
page.on('console', (m) => { if (m.type() === 'error') errors.push('console: ' + m.text()) })

await page.goto('http://app.local/', { waitUntil: 'networkidle' })
await page.waitForTimeout(800)

async function measure(tag) {
  const r = await page.evaluate(() => {
    const bars = [...document.querySelectorAll('nav.lg-bar')]
    return bars.map((b) => {
      const rect = b.getBoundingClientRect()
      const cs = getComputedStyle(b)
      return {
        cls: b.className,
        x: Math.round(rect.x), y: Math.round(rect.y),
        w: Math.round(rect.width), h: Math.round(rect.height),
        pos: cs.position, transform: cs.transform,
      }
    })
  })
  console.log(`\n[${tag}]`)
  r.forEach((b) => console.log('  ', JSON.stringify(b)))
  return r
}

// 进入功能页（底部主导航第 2 个 tab）
await measure('初始（课表页）')
const mainBtns = page.locator('nav.lg-tabbar button')
console.log('底部主导航按钮数:', await mainBtns.count())
await mainBtns.nth(1).click()
await page.waitForTimeout(600)
await measure('进入功能页')

// 功能页上方横栏切到专注（第 3 个）
const funcBtns = page.locator('nav.func-bar button')
console.log('功能横栏按钮数:', await funcBtns.count())
await funcBtns.nth(2).click()
await page.waitForTimeout(200)
await measure('点专注后 200ms')
await page.waitForTimeout(600)
await measure('点专注后 800ms')

// 停在专注页截图
await page.screenshot({ path: 'release/repro_focus.png' })
console.log('\n专注页滚动检查:')
const scroll = await page.evaluate(() => {
  const m = document.querySelector('main')
  const bar = document.querySelector('nav.lg-tabbar')
  return {
    mainScrollHeight: m.scrollHeight, mainClientHeight: m.clientHeight,
    canScroll: m.scrollHeight > m.clientHeight,
    barY: Math.round(bar.getBoundingClientRect().y),
    winH: window.innerHeight,
  }
})
console.log('  ', JSON.stringify(scroll))

// 再切回考试
await funcBtns.nth(0).click()
await page.waitForTimeout(600)
await measure('切回考试后')

console.log('\n页面错误:', errors.length ? errors : '无')
await browser.close()
