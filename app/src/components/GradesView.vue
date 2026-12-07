<template>
  <div>
    <div class="card">
      <div class="row">
        <div>
          <div class="title">成绩</div>
          <div class="muted">有效成绩 · 全部学期</div>
        </div>
        <button class="mini" @click="reload" :disabled="loading">
          {{ loading ? '…' : '刷新' }}
        </button>
      </div>

      <div class="stats" v-if="s.gradeSummary.count">
        <div class="stat">
          <b>{{ s.gradeSummary.average ?? '—' }}</b>
          <span class="muted">加权平均</span>
        </div>
        <div class="stat">
          <b>{{ s.gradeSummary.credits ?? '—' }}</b>
          <span class="muted">总学分</span>
        </div>
        <div class="stat">
          <b>{{ s.gradeSummary.count }}</b>
          <span class="muted">课程数</span>
        </div>
        <div class="stat">
          <b :class="{ bad: s.gradeSummary.failed > 0 }">
            {{ s.gradeSummary.failed ?? 0 }}
          </b>
          <span class="muted">不及格</span>
        </div>
      </div>
    </div>

    <!-- GPA -->
    <div class="card" v-if="s.gradeSummary.count">
      <div class="row">
        <div class="gpa-box">
          <b class="gpa">{{ currentGpa ?? '—' }}</b>
          <span class="muted">GPA / {{ currentScale }}</span>
        </div>
        <select class="sel" :value="s.gpaModel" @change="onModel($event.target.value)">
          <option v-for="m in models" :key="m.key" :value="m.key">{{ m.name }}</option>
        </select>
      </div>

      <div class="gpa-list">
        <div v-for="m in models" :key="m.key" class="gpa-row"
             :class="{ on: m.key === s.gpaModel }">
          <span>{{ m.name }}</span>
          <b>{{ fmt((s.gradeSummary.gpa || {})[m.key]) }}</b>        </div>
      </div>

      <p class="muted" style="margin-top: 10px; font-size: 12px">
        算法来自 <a href="https://github.com/izhx/CSU-GPA" target="_blank" rel="noreferrer">izhx/CSU-GPA</a>
        （标准4分=中南所用、北大算法）与
        <a href="https://github.com/Rafe-Mei/gpa-calculator-gui" target="_blank" rel="noreferrer">Rafe-Mei/gpa-calculator-gui</a>（WES、UofT、5.0线性），均 MIT。
      </p>
    </div>

    <div v-if="!s.grades.length" class="card blank" style="padding: 30px 10px">
      还没有出成绩，考完再来
    </div>

    <div class="card">
      <div class="row">
        <div class="title" style="font-size: 15px">等级考试</div>
        <span class="muted">{{ s.levelExams.length }} 条</span>
      </div>
      <div v-if="!s.levelExams.length" class="muted" style="padding: 10px 0 2px">
        还没有等级考试成绩（四六级 / 计算机等级 / 普通话…）
      </div>
      <div v-for="l in s.levelExams" :key="l.name + l.date" class="grade-row">
        <div class="g-left">
          <div class="g-name">{{ l.name }}</div>
          <div class="muted">
            {{ l.date || '' }}
            <span v-if="l.level_total"> · {{ l.level_total }}</span>
          </div>
        </div>
        <div class="g-right">
          <div class="g-score great">{{ l.score_total || l.level_total || '—' }}</div>
          <div class="g-gp" v-if="l.score_written || l.score_machine">
            笔试 {{ l.score_written || '—' }} · 机试 {{ l.score_machine || '—' }}
          </div>
        </div>
      </div>
    </div>

    <div v-for="group in grouped" :key="group.term" class="card">
      <div class="term">{{ group.term || '未标明学期' }}</div>
      <div v-for="g in group.items" :key="g.name + g.score" class="grade-row">
        <div class="g-left">
          <div class="g-name">{{ g.name }}</div>
          <div class="muted">
            {{ g.nature || g.attr || '' }}
            <span v-if="g.credit"> · {{ g.credit }} 学分</span>
          </div>
        </div>
        <div class="g-right">
          <div class="g-score" :class="scoreClass(g.score_num)">{{ g.score }}</div>
          <div class="g-gp" v-if="gpOf(g) !== null">绩点 {{ gpOf(g).toFixed(1) }}</div>
        </div>
      </div>
    </div>

    <p class="muted" style="text-align: center; margin-top: 16px">
      数据来自教务系统「我的成绩 · 有效成绩查询」
    </p>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { s, loadGrades, loadLevelExams, setGpaModel } from '../state'

const loading = ref(false)

onMounted(async () => {
  loading.value = true
  await Promise.all([loadGrades(), loadLevelExams()])
  loading.value = false
})

async function reload() {
  loading.value = true
  await Promise.all([loadGrades(true), loadLevelExams(true)])
  loading.value = false
}

const models = computed(() => s.gradeSummary.models || [])

const currentGpa = computed(() => {
  const g = (s.gradeSummary.gpa || {})[s.gpaModel]
  return g === null || g === undefined ? null : g
})

const currentScale = computed(() => {
  const m = models.value.find((x) => x.key === s.gpaModel)
  return m ? m.scale.toFixed(1) : '4.0'
})

function fmt(v) {
  return v === null || v === undefined ? '—' : v
}

function gpOf(g) {
  const gp = (g.gp || {})[s.gpaModel]
  return gp === null || gp === undefined ? null : gp
}

function onModel(key) {
  setGpaModel(key)
}

const grouped = computed(() => {
  const map = new Map()
  for (const g of s.grades) {
    const key = g.term || ''
    if (!map.has(key)) map.set(key, [])
    map.get(key).push(g)
  }
  return [...map.entries()]
    .sort((a, b) => b[0].localeCompare(a[0]))
    .map(([term, items]) => ({ term, items }))
})

function scoreClass(num) {
  if (num === null || num === undefined) return ''
  if (num < 60) return 'fail'
  if (num >= 90) return 'great'
  return ''
}
</script>

<style scoped>
.stats {
  display: grid; grid-template-columns: repeat(4, 1fr); gap: 8px;
  margin-top: 14px; padding-top: 14px; border-top: 1px solid var(--line);
}
.stat { display: flex; flex-direction: column; align-items: center; gap: 2px; }
.stat b { font-size: 19px; }
.stat b.bad { color: #d64545; }
.stat .muted { font-size: 11px; }

.gpa-box { display: flex; align-items: baseline; gap: 8px; }
.gpa { font-size: 34px; color: var(--brand); line-height: 1.1; }

.gpa-list { margin-top: 12px; border-top: 1px solid var(--line); padding-top: 8px; }
.gpa-row {
  display: flex; justify-content: space-between; gap: 10px;
  padding: 5px 8px; border-radius: 8px; font-size: 13px; color: #5b6880;
}
.gpa-row.on { background: var(--brand-soft); color: var(--brand); font-weight: 700; }

.term { font-weight: 700; margin-bottom: 8px; }
.grade-row {
  display: flex; align-items: center; justify-content: space-between; gap: 12px;
  padding: 10px 0; border-bottom: 1px solid var(--line);
}
.grade-row:last-child { border-bottom: 0; }
.g-name { font-weight: 600; font-size: 14px; }
.g-right { text-align: right; }
.g-score { font-size: 19px; font-weight: 800; color: #2f7a4a; }
.g-score.great { color: #0b6bcb; }
.g-score.fail { color: #d64545; }
.g-gp { font-size: 11px; color: var(--muted); }

.mini {
  padding: 7px 14px; font-size: 13px;
}
</style>
