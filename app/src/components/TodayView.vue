<template>
  <div>
    <div class="card">
      <div class="row">
        <div>
          <div class="title">{{ dayLabel }}</div>
          <div class="muted">第 {{ s.week }} 周 · {{ todayText }}</div>
        </div>
        <div style="font-size: 26px; font-weight: 800; color: var(--brand)">
          {{ todays.length }}
        </div>
      </div>
    </div>

    <div class="card">
      <div v-if="!todays.length" class="blank" style="padding: 26px 0">
        今天没课，去浪吧
      </div>
      <div v-for="c in todays" :key="c.name + c.sec" class="today-item">
        <div class="today-time">
          {{ timeOf(c) }}
        </div>
        <div class="today-main">
          <div class="n">{{ c.name }}</div>
          <div class="muted">{{ c.room || '地点未填' }}</div>
          <div class="muted">{{ c.teacher || '' }}</div>
        </div>
      </div>
    </div>

    <div class="card" v-if="nextCourse">
      <div class="muted">下一节</div>
      <div class="title" style="margin-top: 4px">{{ nextCourse.name }}</div>
      <div class="muted">{{ nextCourse.room }} · {{ timeOf(nextCourse) }}</div>
    </div>
  </div>
</template>

<script setup>
import { computed } from 'vue'
import { s, todayIndex } from '../state'

const today = todayIndex()
const dayLabel = computed(() => '周' + '一二三四五六日'[today - 1])

const todays = computed(() =>
  s.courses
    .filter((c) => c.day === today)
    .sort((a, b) => (a.sec > b.sec ? 1 : -1))
)

const todayText = computed(() => {
  const d = new Date()
  return `${d.getMonth() + 1} 月 ${d.getDate()} 日`
})

function timeOf(c) {
  const span = s.clock[c.sec]
  return span ? `${span[0]}\n${span[1]}` : c.sec
}

const nextCourse = computed(() => {
  const now = new Date()
  const hhmm = String(now.getHours()).padStart(2, '0') + ':' + String(now.getMinutes()).padStart(2, '0')
  return todays.value.find((c) => {
    const span = s.clock[c.sec]
    return span && span[1] >= hhmm
  })
})
</script>

<style scoped>
.today-time { white-space: pre-line; }
</style>
