import { reactive } from 'vue'
import { data } from './data'
import { cancelAll, pendingCount, scheduleReminders } from './core/notify'

export const SECTIONS = ['01-02', '03-04', '05-06', '07-08', '09-10', '11-12']

const CUSTOM_KEY = 'zn_custom_events'

function loadCustomEvents() {
  try {
    const list = JSON.parse(localStorage.getItem(CUSTOM_KEY) || '[]')
    return Array.isArray(list) ? list : []
  } catch (e) {
    return []
  }
}

function saveCustomEvents(list) {
  localStorage.setItem(CUSTOM_KEY, JSON.stringify(list))
}

function customForWeek(week) {
  return loadCustomEvents()
    .filter((e) => (e.weeks_list || []).includes(week))
    .map((e) => ({ ...e, custom: true }))
}

/** 把 "1-16,18,20" 这样的输入展开成周次数组 */
export function parseWeeks(text, max = 20) {
  const out = new Set()
  String(text || '')
    .split(/[,，\s]+/)
    .filter(Boolean)
    .forEach((part) => {
      const m = part.match(/^(\d+)\s*[-~]\s*(\d+)$/)
      if (m) {
        for (let i = Number(m[1]); i <= Number(m[2]); i++) {
          if (i >= 1 && i <= max) out.add(i)
        }
        return
      }
      const n = Number(part)
      if (Number.isInteger(n) && n >= 1 && n <= max) out.add(n)
    })
  return [...out].sort((a, b) => a - b)
}

export const s = reactive({
  auth: false,
  tab: 'week',
  loading: false,
  error: '',
  toast: '',
  week: 1,
  courses: [],
  weeks: [],
  clock: {},
  semester: '',
  firstMonday: '',
  updatedAt: '',
  remarks: [],
  exams: [],
  examsLoaded: false,
  grades: [],
  gradeSummary: {},
  gradesLoaded: false,
  levelExams: [],
  levelLoaded: false,
  gpaModel: localStorage.getItem('zn_gpa_model') || '',
  uid: '',
  busy: '',
  pushAdvance: Number(localStorage.getItem('zn_push_advance') || 15),
  localRemind: localStorage.getItem('zn_local_remind') === '1',
  localPending: 0,
  remindDays: Number(localStorage.getItem('zn_remind_days') || 7),
  showWeekend: localStorage.getItem('zn_show_weekend') !== '0',
  customEvents: loadCustomEvents(),
  widgetTarget: null,
})

let timer = null
export function say(msg, ms = 2200) {
  s.toast = msg
  clearTimeout(timer)
  timer = setTimeout(() => (s.toast = ''), ms)
}

export function toggleShowWeekend(value) {
  s.showWeekend = !!value
  localStorage.setItem('zn_show_weekend', s.showWeekend ? '1' : '0')
}

export async function addEvent(event) {
  const list = loadCustomEvents()
  const item = {
    id: 'c' + Date.now() + Math.random().toString(36).slice(2, 6),
    name: String(event.name || '新日程').trim(),
    day: Number(event.day) || 1,
    sec: event.sec || SECTIONS[0],
    weeks_list: event.weeks_list && event.weeks_list.length ? event.weeks_list : [s.week],
    room: String(event.room || '').trim(),
    teacher: '',
    note: String(event.note || '').trim(),
  }
  list.push(item)
  saveCustomEvents(list)
  s.customEvents = list
  await loadWeek(s.week)
  await data.syncWidget()
  say('已添加日程')
  return item
}

export async function removeEvent(id) {
  const list = loadCustomEvents().filter((e) => e.id !== id)
  saveCustomEvents(list)
  s.customEvents = list
  await loadWeek(s.week)
  await data.syncWidget()
  say('已删除日程')
}

export function dayOfWeek() {
  const d = new Date().getDay()
  return d === 0 ? 7 : d
}
export const todayIndex = dayOfWeek

function weeksSinceFirstMonday() {
  if (!s.firstMonday) return 1
  const y = +s.firstMonday.slice(0, 4)
  const m = +s.firstMonday.slice(4, 6) - 1
  const d = +s.firstMonday.slice(6, 8)
  const start = new Date(y, m, d)
  const now = new Date()
  const today = new Date(now.getFullYear(), now.getMonth(), now.getDate())
  return Math.floor(Math.floor((today - start) / 86400000) / 7) + 1
}

export function currentWeek() {
  const w = weeksSinceFirstMonday()
  const max = s.weeks.length ? Math.max(...s.weeks) : 20
  return Math.min(Math.max(w, 1), max || 20)
}

export async function loadWeek(week) {
  s.loading = true
  s.error = ''
  try {
    const d = await data.schedule(week)
    s.week = d.week
    s.courses = [...(d.courses || []), ...customForWeek(d.week)]
    s.weeks = d.weeks && d.weeks.length
      ? d.weeks
      : [...Array(Math.max(week, 20)).keys()].map((i) => i + 1)
    s.clock = d.clock || {}
    s.semester = d.semester || ''
    s.firstMonday = d.first_monday || ''
    s.updatedAt = d.updated_at || ''
    s.remarks = d.remarks || []
    s.auth = true
  } catch (e) {
    if (e.status === 404) s.auth = false
    s.error = e.message
  } finally {
    s.loading = false
  }
}

export async function bootstrap() {
  const meta = data.snapshotMeta()
  if (!meta) {
    s.auth = false
    return
  }
  s.auth = true
  s.uid = '本机'
  s.firstMonday = meta.firstMonday || ''
  s.semester = meta.semester || ''
  s.busy = '正在读取本机数据…'
  try {
    await loadWeek(currentWeek())
    data.syncWidget()
  } finally {
    s.busy = ''
  }
}

/** 本机模式登录：打开教务系统，登录后抓取并落盘 */
export async function loginLocal() {
  s.error = ''
  s.busy = '请在弹出的页面里登录教务系统…'
  try {
    const snap = await data.refresh({ onStatus: (t) => (s.busy = t) })
    s.auth = true
    s.uid = '本机'
    const meta = data.snapshotMeta() || {}
    s.firstMonday = meta.firstMonday || ''
    s.semester = meta.semester || ''
    await loadWeek(currentWeek())
    await Promise.all([loadExams(true), loadGrades(true), loadLevelExams(true)])
    data.syncWidget()
    say(`已同步 ${snap.count} 门课（只存在本机）`)
    return true
  } catch (e) {
    s.error = e.message
    return false
  } finally {
    s.busy = ''
  }
}

export async function refresh() {
  s.busy = '请重新登录以刷新…'
  try {
    await data.refresh({ onStatus: (t) => (s.busy = t) })
    await loadWeek(s.week)
    await loadExams(true)
    await loadGrades(true)
    await loadLevelExams(true)
    data.syncWidget()
    say('已刷新')
  } catch (e) {
    s.error = e.message
    say('刷新失败：' + e.message, 3500)
  } finally {
    s.busy = ''
  }
}

export async function loadExams(force = false) {
  if (s.examsLoaded && !force) return
  try {
    const r = await data.exams()
    s.exams = (r.exams || []).slice().sort((a, b) =>
      (a.date + (a.start || '')).localeCompare(b.date + (b.start || '')))
    s.examsLoaded = true
  } catch (e) {
    s.error = e.message
  }
}

export async function loadGrades(force = false) {
  if (s.gradesLoaded && !force) return
  try {
    const r = await data.grades()
    s.grades = r.grades || []
    s.gradeSummary = r.summary || {}
    if (!s.gpaModel || !(s.gradeSummary.gpa || {})[s.gpaModel]) {
      s.gpaModel = s.gradeSummary.default_model || 'standard4'
    }
    s.gradesLoaded = true
  } catch (e) {
    s.error = e.message
  }
}

export async function loadLevelExams(force = false) {
  if (s.levelLoaded && !force) return
  try {
    const r = await data.levelExams()
    s.levelExams = r.level_exams || []
    s.levelLoaded = true
  } catch (e) {
    s.error = e.message
  }
}

export function setGpaModel(key) {
  s.gpaModel = key
  localStorage.setItem('zn_gpa_model', key)
}

export function logout() {
  data.clearSnapshot()
  data.syncWidget()
  s.auth = false
  s.courses = []
  s.exams = []
  s.grades = []
  s.levelExams = []
  s.uid = ''
  s.examsLoaded = false
  s.gradesLoaded = false
  s.levelLoaded = false
}

export { data }

// ------------------------------------------------------------------ 本地通知
export async function enableLocalReminders(advance = s.pushAdvance, days = s.remindDays) {
  const snap = data.snapshot()
  if (!snap) throw new Error('先抓一次课表再开提醒')
  const count = await scheduleReminders(snap, { advance, days })
  s.localRemind = true
  s.localPending = count
  s.pushAdvance = advance
  s.remindDays = days
  localStorage.setItem('zn_local_remind', '1')
  localStorage.setItem('zn_push_advance', String(advance))
  localStorage.setItem('zn_remind_days', String(days))
  say(count ? `已排 ${count} 条本地提醒` : '这些天没有课，没排到提醒')
  return count
}

export async function disableLocalReminders() {
  await cancelAll()
  s.localRemind = false
  s.localPending = 0
  localStorage.setItem('zn_local_remind', '0')
  say('已关闭本地提醒')
}

export async function refreshLocalPending() {
  s.localPending = await pendingCount()
  return s.localPending
}
