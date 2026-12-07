<template>
  <div>
    <LiquidTabBar v-model="active" :tabs="funcs" label="功能导航" />

    <ExamsView v-if="active === 'exam'" />
    <GradesView v-else-if="active === 'grade'" />
    <FocusView v-else />
  </div>
</template>

<script setup>
import { ref, watch } from 'vue'
import LiquidTabBar from './LiquidTabBar.vue'
import ExamsView from './ExamsView.vue'
import GradesView from './GradesView.vue'
import FocusView from './FocusView.vue'

const KEY = 'zn_func_tab'
const funcs = [
  {
    key: 'exam', label: '考试', sub: '期末考试',
    icon: 'M9 4h6v3H9z M7 6H5v14h14V6h-2 M9 12h6 M9 16h4',
  },
  {
    key: 'grade', label: '成绩', sub: '有效成绩',
    icon: 'M5 19V9 M10 19V5 M15 19v-7 M20 19V8',
  },
  {
    key: 'focus', label: '专注', sub: '番茄钟',
    icon: 'M12 8v4l3 2 M9 2h6 M12 5a8 8 0 1 0 0 16 8 8 0 0 0 0-16z',
  },
]

const saved = typeof localStorage !== 'undefined' ? localStorage.getItem(KEY) : ''
const active = ref(funcs.some((f) => f.key === saved) ? saved : 'exam')

watch(active, (key) => {
  try { localStorage.setItem(KEY, key) } catch (e) {}
})
</script>
