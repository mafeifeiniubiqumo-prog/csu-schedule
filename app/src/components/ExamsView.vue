<template>
  <div>
    <div class="card">
      <div class="row">
        <div>
          <div class="title">期末考试</div>
          <div class="muted">{{ s.semester || '—' }} · 共 {{ s.exams.length }} 场</div>
        </div>
        <button class="mini" @click="reload" :disabled="loading">
          {{ loading ? '…' : '刷新' }}
        </button>
      </div>
    </div>

    <div v-if="!s.exams.length" class="card blank" style="padding: 30px 10px">
      教务还没排考，等通知吧
    </div>

    <div v-for="e in s.exams" :key="e.name + e.date + e.start" class="card exam">
      <div class="row">
        <div class="when">
          <b>{{ mmdd(e.date) }}</b>
          <span class="muted">{{ weekday(e.date) }} {{ e.start || '' }}-{{ e.end || '' }}</span>
        </div>
        <span class="badge" :class="stateOf(e).cls">{{ stateOf(e).text }}</span>
      </div>

      <div class="name">{{ e.name }}</div>

      <div class="kv"><span class="muted">考场</span><span>{{ e.room || '—' }}</span></div>
      <div class="kv"><span class="muted">座位号</span><span>{{ e.seat || '—' }}</span></div>
      <div class="kv"><span class="muted">阶段</span><span>{{ e.stage || '—' }}</span></div>
      <div class="kv" v-if="e.note"><span class="muted">备注</span><span>{{ e.note }}</span></div>
    </div>

    <p class="muted" style="text-align: center; margin-top: 16px">
      数据来自教务系统「我的考试 · 考试安排查询」，排考有变动记得刷新
    </p>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { s, loadExams } from '../state'

const loading = ref(false)

onMounted(async () => {
  loading.value = true
  await loadExams()
  loading.value = false
})

async function reload() {
  loading.value = true
  await loadExams(true)
  loading.value = false
}

function parseDate(text) {
  if (!text) return null
  const [y, m, d] = text.split('-').map(Number)
  return new Date(y, m - 1, d)
}

function daysTo(text) {
  const d = parseDate(text)
  if (!d) return null
  const now = new Date()
  const today = new Date(now.getFullYear(), now.getMonth(), now.getDate())
  return Math.round((d - today) / 86400000)
}

function mmdd(text) {
  return text ? text.slice(5).replace('-', '/') : '—'
}

function weekday(text) {
  const d = parseDate(text)
  return d ? '周' + '日一二三四五六'[d.getDay()] : ''
}

function stateOf(e) {
  const n = daysTo(e.date)
  if (n === null) return { text: '待定', cls: '' }
  if (n < 0) return { text: '已结束', cls: 'done' }
  if (n === 0) return { text: '今天', cls: 'today' }
  if (n === 1) return { text: '明天', cls: 'soon' }
  return { text: `${n} 天后`, cls: n <= 7 ? 'soon' : '' }
}
</script>

<style scoped>
.exam .when { display: flex; flex-direction: column; gap: 2px; }
.exam .when b { font-size: 20px; }
.exam .name { font-weight: 700; margin: 10px 0 8px; font-size: 16px; }
.kv { display: flex; justify-content: space-between; gap: 14px; padding: 3px 0; font-size: 14px; }

.badge {
  font-size: 12px; padding: 4px 10px; border-radius: 999px;
  background: #eef1f7; color: #5b6880; font-weight: 600;
}
.badge.soon { background: #fff1e6; color: #c2620f; }
.badge.today { background: #ffe6e6; color: #c02b2b; }
.badge.done { background: #eef1f7; color: #98a2b3; }

.mini {
  padding: 7px 14px; font-size: 13px;
}
</style>
