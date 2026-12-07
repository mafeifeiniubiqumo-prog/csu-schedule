<template>
  <div>
    <!-- 计时盘 -->
    <div class="card timer-card">
      <div class="modes">
        <button :class="{ on: mode === 'focus' }" :disabled="running" @click="setMode('focus')">专注</button>
        <button :class="{ on: mode === 'break' }" :disabled="running" @click="setMode('break')">短休息</button>
        <button :class="{ on: mode === 'long' }" :disabled="running" @click="setMode('long')">长休息</button>
      </div>

      <div class="dial">
        <svg viewBox="0 0 200 200" aria-hidden="true">
          <circle class="track" cx="100" cy="100" r="86" />
          <circle class="fill" cx="100" cy="100" r="86"
                  :stroke-dasharray="C" :stroke-dashoffset="dashOffset" />
        </svg>
        <div class="dial-inner">
          <div class="phase">{{ phaseText }}</div>
          <div class="clock">{{ mmss }}</div>
          <div class="round">第 {{ round }} 轮 · 完成 {{ totalDone }} 个番茄</div>
        </div>
      </div>

      <div class="actions">
        <button class="btn" @click="toggle">{{ running ? '暂停' : (remaining < total ? '继续' : '开始') }}</button>
        <div class="minor">
          <button @click="reset">重置</button>
          <button @click="skip">跳过</button>
        </div>
      </div>
    </div>

    <!-- 时长设置 -->
    <div class="card">
      <div class="title" style="font-size: 15px; margin-bottom: 10px">时长设置</div>

      <div class="set-row">
        <span>专注时长</span>
        <div class="stepper">
          <button :disabled="running || focusMin <= 5" @click="setFocusMin(focusMin - 5)">−</button>
          <b>{{ focusMin }} 分钟</b>
          <button :disabled="running || focusMin >= 120" @click="setFocusMin(focusMin + 5)">＋</button>
        </div>
      </div>
      <div class="presets">
        <button v-for="n in [15, 25, 45, 60]" :key="'f' + n"
                :class="{ on: focusMin === n }" :disabled="running" @click="setFocusMin(n)">
          {{ n }} 分
        </button>
      </div>

      <div class="set-row" style="margin-top: 14px">
        <span>短休息</span>
        <div class="stepper">
          <button :disabled="running || breakMin <= 1" @click="setBreakMin(breakMin - 1)">−</button>
          <b>{{ breakMin }} 分钟</b>
          <button :disabled="running || breakMin >= 30" @click="setBreakMin(breakMin + 1)">＋</button>
        </div>
      </div>
      <div class="presets">
        <button v-for="n in [3, 5, 10, 15]" :key="'b' + n"
                :class="{ on: breakMin === n }" :disabled="running" @click="setBreakMin(n)">
          {{ n }} 分
        </button>
      </div>

      <div class="set-row" style="margin-top: 14px">
        <span>长休息（每 4 轮）</span>
        <div class="stepper">
          <button :disabled="running || longMin <= 5" @click="setLongMin(longMin - 5)">−</button>
          <b>{{ longMin }} 分钟</b>
          <button :disabled="running || longMin >= 60" @click="setLongMin(longMin + 5)">＋</button>
        </div>
      </div>

      <div class="toggles">
        <label><input type="checkbox" v-model="autoNext" @change="saveSettings" /> 自动开始下一段</label>
        <label><input type="checkbox" v-model="vibrate" @change="saveSettings" /> 结束振动提醒</label>
      </div>
    </div>

    <!-- 统计 -->
    <div class="card">
      <div class="row">
        <div class="title" style="font-size: 15px">专注记录</div>
        <span class="muted">{{ todayDate }}</span>
      </div>
      <div class="stats">
        <div class="stat"><b>{{ todayDone }}</b><span class="muted">今日番茄</span></div>
        <div class="stat"><b>{{ todayMinutes }}</b><span class="muted">今日专注 / 分钟</span></div>
        <div class="stat"><b>{{ totalDone }}</b><span class="muted">累计番茄</span></div>
      </div>
      <p class="muted" style="font-size: 12px; margin-top: 12px">
        记录只保存在本机；切换模式或调整时长会重置当前计时。
      </p>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, onUnmounted } from 'vue'
import { say } from '../state'

const K = {
  focus: 'zn_focus_min',
  break: 'zn_break_min',
  long: 'zn_focus_long_min',
  auto: 'zn_focus_auto',
  vibe: 'zn_focus_vibrate',
  stats: 'zn_focus_stats',
}

function num(key, def) {
  try {
    const v = Number(localStorage.getItem(key))
    return Number.isFinite(v) && v > 0 ? v : def
  } catch (e) { return def }
}
function flag(key, def) {
  try {
    const v = localStorage.getItem(key)
    return v === null ? def : v === '1'
  } catch (e) { return def }
}
function readStats() {
  try { return JSON.parse(localStorage.getItem(K.stats) || '{}') } catch (e) { return {} }
}
function dateKey(d = new Date()) {
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`
}

const focusMin = ref(num(K.focus, 25))
const breakMin = ref(num(K.break, 5))
const longMin = ref(num(K.long, 15))
const autoNext = ref(flag(K.auto, false))
const vibrate = ref(flag(K.vibe, true))

const stored = readStats()
const totalDone = ref(Number(stored.total) || 0)
const todayDone = ref(stored.date === dateKey() ? Number(stored.today) || 0 : 0)
const todayMinutes = ref(stored.date === dateKey() ? Number(stored.minutes) || 0 : 0)

function saveStats() {
  try {
    localStorage.setItem(K.stats, JSON.stringify({
      date: dateKey(),
      today: todayDone.value,
      minutes: todayMinutes.value,
      total: totalDone.value,
    }))
  } catch (e) {}
}
function saveSettings() {
  try {
    localStorage.setItem(K.focus, String(focusMin.value))
    localStorage.setItem(K.break, String(breakMin.value))
    localStorage.setItem(K.long, String(longMin.value))
    localStorage.setItem(K.auto, autoNext.value ? '1' : '0')
    localStorage.setItem(K.vibe, vibrate.value ? '1' : '0')
  } catch (e) {}
}

const mode = ref('focus')
const running = ref(false)
const total = ref(focusMin.value * 60)
const remaining = ref(total.value)
let endAt = 0
let tick = null

const R = 86
const C = 2 * Math.PI * R
const mmss = computed(() => {
  const v = Math.max(0, remaining.value)
  return `${String(Math.floor(v / 60)).padStart(2, '0')}:${String(v % 60).padStart(2, '0')}`
})
const progress = computed(() => (total.value > 0 ? (total.value - remaining.value) / total.value : 0))
const dashOffset = computed(() => C * (1 - Math.min(Math.max(progress.value, 0), 1)))
const phaseText = computed(() => ({
  focus: '专注时间', break: '短休息', long: '长休息',
}[mode.value]))
const round = computed(() => Math.floor(totalDone.value / 4) + 1)
const todayDate = computed(() => {
  const d = new Date()
  return `${d.getMonth() + 1} 月 ${d.getDate()} 日`
})

function durationFor(m) {
  return (m === 'focus' ? focusMin.value : m === 'break' ? breakMin.value : longMin.value) * 60
}
function resetTimer() {
  pause()
  total.value = durationFor(mode.value)
  remaining.value = total.value
}
function setMode(m) {
  if (running.value) return
  mode.value = m
  resetTimer()
}
function setFocusMin(v) {
  if (running.value) return
  focusMin.value = Math.min(120, Math.max(5, v))
  saveSettings()
  if (mode.value === 'focus') resetTimer()
}
function setBreakMin(v) {
  if (running.value) return
  breakMin.value = Math.min(30, Math.max(1, v))
  saveSettings()
  if (mode.value === 'break') resetTimer()
}
function setLongMin(v) {
  if (running.value) return
  longMin.value = Math.min(60, Math.max(5, v))
  saveSettings()
  if (mode.value === 'long') resetTimer()
}

function buzz() {
  if (!vibrate.value) return
  try { navigator.vibrate && navigator.vibrate([180, 90, 180, 90, 300]) } catch (e) {}
}

function update() {
  const left = Math.max(0, Math.ceil((endAt - Date.now()) / 1000))
  // 只在秒数真正变化时更新，避免 250ms 高频重渲染整个组件树
  // （WebView 里频繁重排会让 fixed 任务栏定位异常）
  if (left !== remaining.value) remaining.value = left
  if (left <= 0) finish()
}

function start() {
  if (running.value) return
  if (remaining.value <= 0) resetTimer()
  running.value = true
  endAt = Date.now() + remaining.value * 1000
  clearInterval(tick)
  tick = setInterval(update, 250)
  update()
}
function pause() {
  if (tick) { clearInterval(tick); tick = null }
  if (running.value) {
    remaining.value = Math.max(0, Math.ceil((endAt - Date.now()) / 1000))
    running.value = false
  }
}
function toggle() { running.value ? pause() : start() }

function finish() {
  clearInterval(tick)
  tick = null
  running.value = false
  remaining.value = 0
  buzz()

  const wasFocus = mode.value === 'focus'
  if (wasFocus) {
    totalDone.value += 1
    todayDone.value += 1
    todayMinutes.value += focusMin.value
    saveStats()
    say(`完成一个番茄，专注 ${focusMin.value} 分钟`)
  } else {
    say('休息结束，继续加油')
  }

  mode.value = wasFocus ? (totalDone.value % 4 === 0 ? 'long' : 'break') : 'focus'
  total.value = durationFor(mode.value)
  remaining.value = total.value
  if (autoNext.value) start()
}

function skip() {
  // 跳过不计数，直接切换到下一段
  pause()
  const wasFocus = mode.value === 'focus'
  mode.value = wasFocus ? 'break' : 'focus'
  resetTimer()
}

function onVisible() { if (running.value && !document.hidden) update() }

onMounted(() => document.addEventListener('visibilitychange', onVisible))
onUnmounted(() => {
  document.removeEventListener('visibilitychange', onVisible)
  if (tick) clearInterval(tick)
})
</script>

<style scoped>
.modes {
  display: flex; gap: 6px; padding: 4px; margin-bottom: 14px;
  background: var(--lg-container);
  border: .5px solid var(--lg-halo); border-radius: 999px;
  backdrop-filter: var(--lg-blur); -webkit-backdrop-filter: var(--lg-blur);
}
.modes button {
  flex: 1; border: 0; background: transparent; box-shadow: none;
  padding: 7px 0; font-size: 13px; font-weight: 600;
}
.modes button.on {
  color: var(--lg-accent); background: rgba(0, 136, 255, .12);
  box-shadow: inset 0 .5px 0 rgba(255,255,255,.5);
}

.timer-card { text-align: center; }
.dial { position: relative; width: 200px; height: 200px; margin: 2px auto 16px; }
.dial svg { width: 100%; height: 100%; transform: rotate(-90deg); }
.dial circle { fill: none; stroke-width: 9; stroke-linecap: round; }
.dial .track { stroke: #eef1f7; }
.dial .fill {
  stroke: var(--brand);
  transition: stroke-dashoffset .3s linear;
}
.dial-inner {
  position: absolute; inset: 0; display: flex; flex-direction: column;
  align-items: center; justify-content: center; gap: 2px;
}
.phase { font-size: 12px; color: var(--muted); }
.clock {
  font-size: 42px; font-weight: 800; letter-spacing: .02em;
  font-variant-numeric: tabular-nums; line-height: 1.15;
}
.round { font-size: 11px; color: var(--muted); }

.actions .btn { font-size: 15px; }
.minor { display: flex; gap: 10px; margin-top: 10px; }
.minor button {
  flex: 1; padding: 9px 0; font-size: 13px;
}

.set-row {
  display: flex; align-items: center; justify-content: space-between; gap: 10px;
  font-size: 14px;
}
.stepper { display: flex; align-items: center; gap: 8px; }
.stepper button {
  width: 30px; height: 30px; color: var(--lg-accent);
  font-size: 17px; line-height: 1;
}
.stepper button:disabled { opacity: .4; }
.stepper b { min-width: 66px; text-align: center; font-size: 14px; }

.presets { display: flex; gap: 6px; margin-top: 8px; }
.presets button {
  flex: 1; padding: 6px 0; font-size: 12px;
}
.presets button.on {
  color: var(--lg-accent); background: rgba(0, 136, 255, .12); font-weight: 700;
}
.presets button:disabled { opacity: .6; }

.toggles {
  display: flex; flex-wrap: wrap; gap: 8px 18px;
  margin-top: 14px; padding-top: 12px; border-top: 1px solid var(--line);
  font-size: 13px; color: #4c5870;
}
.toggles label { display: flex; align-items: center; gap: 6px; }
.toggles input { width: 15px; height: 15px; accent-color: var(--brand); }

.stats { display: grid; grid-template-columns: repeat(3, 1fr); gap: 8px; margin-top: 12px; }
.stat { display: flex; flex-direction: column; align-items: center; gap: 2px; }
.stat b { font-size: 22px; color: var(--brand); }
.stat .muted { font-size: 11px; }

@media (prefers-color-scheme: dark) {
  .modes { background: var(--lg-container); }
  .modes button.on, .presets button.on { background: rgba(0, 145, 255, .18); }
  .dial .track { stroke: rgba(255,255,255,.12); }
}
</style>
