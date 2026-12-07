<template>
  <div>
    <div class="card">
      <div class="title">账号</div>
      <div class="kv"><span class="muted">学号</span><span>{{ s.uid || '—' }}</span></div>
      <div class="kv"><span class="muted">学期</span><span>{{ s.semester || '—' }}</span></div>
      <div class="kv"><span class="muted">第一周周一</span><span>{{ s.firstMonday || '—' }}</span></div>
      <div class="kv"><span class="muted">课表更新时间</span><span>{{ s.updatedAt || '—' }}</span></div>
    </div>

    <div class="card">
      <div class="title">上课提醒（本地通知）</div>
      <p class="muted" style="margin: 6px 0 12px">
        不经过任何推送服务，手机自己定时弹；App 关掉也能响（系统调度）。
      </p>

      <div class="row" style="margin-bottom: 10px">
        <span class="muted">提前多久</span>
        <select v-model.number="advance" class="sel">
          <option v-for="m in choices" :key="m" :value="m">{{ m }} 分钟</option>
        </select>
      </div>
      <div class="row" style="margin-bottom: 12px">
        <span class="muted">排未来</span>
        <select v-model.number="days" class="sel">
          <option v-for="d in [3, 7, 14]" :key="d" :value="d">{{ d }} 天</option>
        </select>
      </div>

      <button class="btn" @click="turnOnLocal">
        {{ s.localRemind ? `重新排（当前 ${s.localPending} 条待发）` : '开启本地提醒' }}
      </button>
      <button v-if="s.localRemind" class="btn plain" style="margin-top: 10px"
              @click="turnOffLocal">关闭提醒</button>
      <p v-if="msg" class="err">{{ msg }}</p>
      <p class="muted" style="margin-top: 10px; font-size: 12px">
        提醒时间由本机课表 + 作息算出，一条通知对应一节课；改了课表记得重新排。
      </p>
    </div>

    <div class="card">
      <div class="title">课表</div>
      <p class="muted" style="margin: 6px 0 12px">
        「重新抓取」会再打开一次教务登录页。
      </p>
      <button class="btn ghost" :disabled="!!s.busy" @click="refresh">重新抓取课表</button>
      <button class="btn" style="margin-top: 10px" @click="downloadIcs">导出日历（.ics）</button>
    </div>

    <div class="card">
      <div class="title">作息时间</div>
      <p class="muted" style="margin: 6px 0 8px">来自学校官网公示，内置在 App 里</p>
      <div v-for="(span, key) in s.clock" :key="key" class="kv">
        <span class="muted">{{ key.replace('-', '~') }} 节</span>
        <span>{{ span[0] }} - {{ span[1] }}</span>
      </div>
    </div>

    <p class="muted" style="text-align: center; margin-top: 18px">
      数据来自中南大学教务系统 · 本 App 不做任何缓存分发
    </p>
  </div>
</template>

<script setup>
import { ref } from 'vue'
import {
  s, refresh, say, data, enableLocalReminders, disableLocalReminders,
} from '../state'

const choices = [5, 10, 15, 20, 30, 60]
const advance = ref(s.pushAdvance || 15)
const days = ref(s.remindDays || 7)
const msg = ref('')

async function turnOnLocal() {
  msg.value = ''
  try {
    await enableLocalReminders(advance.value, days.value)
  } catch (e) {
    msg.value = e.message || String(e)
  }
}

async function turnOffLocal() {
  msg.value = ''
  try {
    await disableLocalReminders()
  } catch (e) {
    msg.value = e.message || String(e)
  }
}

function downloadIcs() {
  const text = data.icsText()
  const blob = new Blob([text], { type: 'text/calendar;charset=utf-8' })
  const a = document.createElement('a')
  a.href = URL.createObjectURL(blob)
  a.download = 'schedule.ics'
  document.body.appendChild(a)
  a.click()
  a.remove()
  URL.revokeObjectURL(a.href)
  say('已开始下载，可导入系统日历')
}
</script>

<style scoped>
.kv { display: flex; justify-content: space-between; gap: 14px; padding: 6px 0; font-size: 14px; }
.file-btn { position: relative; overflow: hidden; display: block; text-align: center; }
.file-btn input { display: none; }
</style>
