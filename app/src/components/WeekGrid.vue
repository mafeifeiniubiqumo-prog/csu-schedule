<template>
  <div>
    <div class="weekbar">
      <button :disabled="s.week <= 1" @click="go(-1)">‹</button>
      <div class="week-meta">
        <b>第 {{ s.week }} 周</b>
        <div class="muted range">{{ rangeText || s.semester || '—' }}</div>
        <div v-if="rangeText" class="muted semester">{{ s.semester || '—' }}</div>
      </div>
      <button :disabled="s.week >= maxWeek" @click="go(1)">›</button>
    </div>

    <div class="week-tools">
      <button class="btn ghost" @click="openEditor">＋ 添加日程</button>
      <label class="weekend-toggle">
        <input type="checkbox" :checked="s.showWeekend" @change="onWeekend" />
        <span>显示周末</span>
      </label>
    </div>

    <div class="grid" :style="{ gridTemplateColumns: '42px repeat(' + visibleDays.length + ', 1fr)' }">
      <div></div>
      <div v-for="d in visibleDays" :key="'h' + d" class="gh" :class="{ today: d === today }">
        <span>{{ weekNames[d - 1] }}</span>
        <span v-if="dayDate(d)" class="dt">{{ dayDate(d) }}</span>
      </div>

      <template v-for="sec in rows" :key="sec">
        <div class="sec">
          <span class="k">{{ sec.replace('-', '~') }}</span>
          <span class="t">{{ s.clock[sec] ? s.clock[sec][0] : '' }}</span>
        </div>
        <div v-for="d in visibleDays" :key="sec + '-' + d" class="cell">
          <div
            v-for="c in cells(d, sec)"
            :key="c.id || (c.name + c.weeks + c.room)"
            class="course"
            :class="{ custom: c.custom }"
            :style="{ background: color(c.name) }"
            @click="open(c)"
          >
            <div class="n">{{ c.name }}</div>
            <div class="r">{{ c.room || '—' }}</div>
          </div>
        </div>
      </template>
    </div>

    <div v-if="!s.loading && s.courses.length === 0" class="blank">这一周没有课</div>

    <div v-if="s.remarks.length" class="card" style="margin-top: 14px">
      <div class="title" style="font-size: 15px; margin-bottom: 6px">实践课 / 备注</div>
      <div v-for="r in s.remarks" :key="r.name" class="muted" style="padding: 2px 0">
        {{ r.name }} {{ r.teacher }} {{ r.weeks }}
      </div>
    </div>

    <!-- 今日整合到课表下方 -->
    <div class="section-head">
      <span class="bar"></span>
      <span>今日课程</span>
      <span class="muted">第 {{ s.week }} 周 · 周{{ '一二三四五六日'[today - 1] }}</span>
    </div>
    <TodayView />

    <!-- 课程详情 -->
    <div v-if="detail" class="sheet-mask" @click.self="detail = null">
      <div class="sheet">
        <div class="title">{{ detail.name }}</div>
        <p class="muted" style="margin: 6px 0 14px">
          {{ detail.teacher || (detail.custom ? '自定义日程' : '教师未填') }}
        </p>
        <div class="kv"><span class="muted">时间</span><span>{{ timeText(detail) }}</span></div>
        <div class="kv"><span class="muted">地点</span><span>{{ detail.room || '未填' }}</span></div>
        <div class="kv"><span class="muted">周次</span><span>{{ detail.weeks || '—' }}</span></div>
        <div class="kv">
          <span class="muted">上课周</span>
          <span>{{ (detail.weeks_list || []).join(', ') }}</span>
        </div>
        <div v-if="detail.note" class="kv"><span class="muted">备注</span><span>{{ detail.note }}</span></div>
        <button class="btn" style="margin-top: 16px" @click="detail = null">知道了</button>
      </div>
    </div>

    <!-- 添加 / 管理日程 -->
    <div v-if="editor" class="sheet-mask" @click.self="editor = false">
      <div class="sheet editor">
        <div class="title">添加日程</div>
        <div class="field">
          <div class="label">名称</div>
          <input v-model="form.name" placeholder="例如：部门例会" />
        </div>

        <div class="two-col">
          <div class="field">
            <div class="label">星期</div>
            <select class="sel" v-model.number="form.day">
              <option v-for="d in 7" :key="d" :value="d">周{{ weekNames[d - 1] }}</option>
            </select>
          </div>
          <div class="field">
            <div class="label">节次</div>
            <select class="sel" v-model="form.sec">
              <option v-for="sec in SECTIONS" :key="sec" :value="sec">
                {{ sec.replace('-', '~') }}
              </option>
            </select>
          </div>
        </div>

        <div class="field">
          <div class="label">周次（如 1-16 或 1,3,5）</div>
          <input v-model="form.weeks" placeholder="1-16" />
        </div>
        <div class="field">
          <div class="label">地点</div>
          <input v-model="form.room" placeholder="可不填" />
        </div>
        <div class="field">
          <div class="label">备注</div>
          <input v-model="form.note" placeholder="可不填" />
        </div>

        <p v-if="formError" class="err">{{ formError }}</p>
        <button class="btn" @click="save">保存日程</button>
        <button class="btn plain" style="margin-top: 8px" @click="editor = false">取消</button>

        <div class="section-head"><span class="bar"></span><span>我的日程</span></div>
        <div v-if="!s.customEvents.length" class="muted">还没有自定义日程</div>
        <div v-for="e in s.customEvents" :key="e.id" class="custom-row">
          <div>
            <b>{{ e.name }}</b>
            <div class="muted">
              周{{ weekNames[e.day - 1] }} · {{ e.sec.replace('-', '~') }} ·
              第 {{ (e.weeks_list || []).join(', ') }} 周
            </div>
          </div>
          <button class="mini" @click="remove(e.id)">删除</button>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, watch, nextTick } from 'vue'
import {
  s, SECTIONS, todayIndex, loadWeek, toggleShowWeekend,
  addEvent, removeEvent, parseWeeks,
} from '../state'
import TodayView from './TodayView.vue'

const weekNames = ['一', '二', '三', '四', '五', '六', '日']
const detail = ref(null)
const editor = ref(false)

// 从桌面小组件点击进来：定位到对应课程的详情
watch(() => s.widgetTarget, async (target) => {
  if (!target || !target.course) return
  await nextTick()
  const matched = s.courses.find((c) =>
    c.name === target.course &&
    Number(c.day) === Number(target.day) &&
    c.sec === target.sec
  )
  detail.value = matched || {
    name: target.course,
    sec: target.sec,
    room: target.room || '',
    weeks_list: [Number(target.week)].filter(Boolean),
    custom: false,
  }
  s.widgetTarget = null
}, { immediate: true })

const formError = ref('')
const form = ref(blankForm())
const today = todayIndex()

function blankForm() {
  return {
    name: '',
    day: todayIndex(),
    sec: SECTIONS[0],
    weeks: String(s.week),
    room: '',
    note: '',
  }
}

const visibleDays = computed(() => (s.showWeekend ? [1, 2, 3, 4, 5, 6, 7] : [1, 2, 3, 4, 5]))

// 只显示时间表里真实存在的节次
const rows = computed(() => {
  const keys = Object.keys(s.clock || {})
  const usable = keys.length ? SECTIONS.filter((k) => keys.includes(k)) : SECTIONS
  return usable.length ? usable : SECTIONS
})

const maxWeek = computed(() => (s.weeks.length ? Math.max(...s.weeks) : 20))

function fromYmd(text) {
  if (!/^\d{8}$/.test(text || '')) return null
  return new Date(Number(text.slice(0, 4)), Number(text.slice(4, 6)) - 1, Number(text.slice(6, 8)))
}

const rangeText = computed(() => {
  const first = fromYmd(s.firstMonday)
  if (!first) return ''
  const start = new Date(first.getTime())
  start.setDate(start.getDate() + (s.week - 1) * 7)
  const end = new Date(start.getTime())
  end.setDate(end.getDate() + 6)
  return `${start.getMonth() + 1}月${start.getDate()}日 - ${end.getMonth() + 1}月${end.getDate()}日`
})

/** 表头每一列（周一～周日）对应的日期，按当前周次从开学第一周推算 */
function dayDate(day) {
  const first = fromYmd(s.firstMonday)
  if (!first) return ''
  const d = new Date(first.getTime())
  d.setDate(d.getDate() + (s.week - 1) * 7 + day - 1)
  return `${d.getMonth() + 1}/${d.getDate()}`
}

function cells(day, sec) {
  return s.courses.filter((c) => c.day === day && c.sec === sec)
}

function go(delta) {
  const next = s.week + delta
  if (next < 1 || next > maxWeek.value) return
  loadWeek(next)
}

function open(c) {
  detail.value = c
}

function timeText(c) {
  const span = s.clock[c.sec]
  return span ? `${span[0]} - ${span[1]}（${c.sec.replace('-', '~')} 节）` : c.sec
}

function onWeekend(e) {
  toggleShowWeekend(e.target.checked)
}

function openEditor() {
  form.value = blankForm()
  formError.value = ''
  editor.value = true
}

async function save() {
  const weeks = parseWeeks(form.value.weeks)
  if (!form.value.name.trim()) {
    formError.value = '请填写日程名称'
    return
  }
  if (!weeks.length) {
    formError.value = '请填写有效周次，如 1-16 或 1,3,5'
    return
  }
  formError.value = ''
  await addEvent({ ...form.value, weeks_list: weeks })
  editor.value = false
}

async function remove(id) {
  await removeEvent(id)
}

// 半透明玻璃色，配合全局 .course 的 backdrop-filter
const PALETTE = [
  'rgba(59,125,216,.58)', 'rgba(224,102,61,.55)', 'rgba(63,158,106,.55)',
  'rgba(139,92,246,.55)', 'rgba(14,154,167,.55)', 'rgba(212,72,127,.55)',
  'rgba(192,135,58,.55)', 'rgba(79,107,216,.55)', 'rgba(91,154,47,.55)',
  'rgba(176,70,63,.55)',
]

function color(name) {
  let h = 0
  for (let i = 0; i < name.length; i++) h = (h * 31 + name.charCodeAt(i)) % 9973
  return PALETTE[h % PALETTE.length]
}
</script>

<style scoped>
.kv { display: flex; justify-content: space-between; gap: 14px; padding: 7px 0; font-size: 14px; }

.weekbar b { font-size: 16px; }
.week-meta { text-align: center; line-height: 1.25; }
.week-meta .range { font-size: 11px; color: var(--brand); }
.week-meta .semester { font-size: 10px; opacity: .75; }

.week-tools {
  display: flex; align-items: center; gap: 10px; margin: 10px 0;
}
.week-tools .btn { flex: 1; min-height: 38px; font-size: 13px; }
.weekend-toggle {
  display: flex; align-items: center; gap: 6px;
  padding: 8px 12px; border-radius: 999px;
  background: var(--lg-container); border: .5px solid var(--lg-halo);
  backdrop-filter: var(--lg-blur); -webkit-backdrop-filter: var(--lg-blur);
  font-size: 12px; white-space: nowrap;
}
.weekend-toggle input { width: 15px; height: 15px; margin: 0; accent-color: var(--lg-accent); }

.section-head {
  display: flex; align-items: center; gap: 8px;
  margin: 18px 2px 10px; font-size: 15px; font-weight: 700;
}
.section-head .bar {
  width: 4px; height: 15px; border-radius: 3px;
  background: linear-gradient(180deg, #3f9bff, #0b6bcb);
}
.section-head .muted { margin-left: auto; font-size: 11px; font-weight: 400; }

.editor .field { margin-bottom: 9px; }
.two-col { display: flex; gap: 10px; }
.two-col .field { flex: 1; min-width: 0; }
.two-col .sel { width: 100%; }
.custom-row {
  display: flex; align-items: center; justify-content: space-between; gap: 10px;
  padding: 8px 0; border-bottom: 1px solid var(--line);
}
.custom-row:last-child { border-bottom: 0; }
</style>
