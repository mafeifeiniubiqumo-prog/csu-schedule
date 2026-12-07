<template>
  <nav
    ref="bar"
    class="lg-bar"
    :class="fixed ? 'lg-tabbar' : 'func-bar'"
    :style="{
      '--lg-index': index,
      '--lg-count': tabs.length,
    }"
    :aria-label="label"
    role="tablist"
  >
    <span class="lg-indicator" aria-hidden="true"></span>
    <span ref="transfer" class="lg-transfer" aria-hidden="true"></span>
    <button
      v-for="(t, i) in tabs"
      :key="t.key"
      role="tab"
      :aria-selected="modelValue === t.key"
      :class="{ on: modelValue === t.key }"
      @click="onTab(i)"
    >
      <span class="lg-tab-content">
        <span class="ico">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor"
               stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">
            <path :d="t.icon" />
          </svg>
        </span>
        <span class="lab">{{ t.label }}</span>
        <span v-if="!fixed && t.sub" class="sub">{{ t.sub }}</span>
      </span>
    </button>
  </nav>
</template>

<script setup>
import { ref, computed, watch, nextTick, onUnmounted } from 'vue'

const props = defineProps({
  tabs: { type: Array, required: true },
  modelValue: { type: String, required: true },
  fixed: { type: Boolean, default: false },
  label: { type: String, default: '导航' },
})
const emit = defineEmits(['update:modelValue'])

const bar = ref(null)
const transfer = ref(null)
let glassAnim = null

const index = computed(() => {
  const i = props.tabs.findIndex((t) => t.key === props.modelValue)
  return i < 0 ? 0 : i
})

/**
 * 液态玻璃转移动效。只由 tab 切换触发，不接管任何指针事件。
 * 不用 fill:forwards —— 动画结束自动回到 CSS 的 opacity:0，
 * 避免 WebView 中残留 transform 让整个任务栏被缩放。
 */
function playTransfer(from, to) {
  if (!bar.value || !transfer.value) return
  if (from === to) return
  const cw = bar.value.clientWidth
  if (!cw || cw <= props.tabs.length * 8) return
  const w = (cw - 8) / props.tabs.length
  if (!(w > 0) || !Number.isFinite(w)) return

  const fromX = 4 + from * w
  const toX = 4 + to * w
  const midX = (fromX + toX) / 2
  const stretch = Math.max(1, Math.min(1.6, 1 + Math.abs(toX - fromX) / (w * 2.2)))

  const el = transfer.value
  if (glassAnim) {
    glassAnim.onfinish = null
    glassAnim.cancel()
    glassAnim = null
  }
  el.classList.remove('run')
  void el.offsetWidth
  el.classList.add('run')
  glassAnim = el.animate([
    { transform: `translateX(${fromX}px) scale(1, 1)`, opacity: .9, offset: 0 },
    { transform: `translateX(${midX}px) scale(${stretch}, .86)`, opacity: 1, offset: .4 },
    { transform: `translateX(${toX}px) scale(1, 1)`, opacity: 0, offset: 1 },
  ], { duration: 420, easing: 'cubic-bezier(.22, 1, .36, 1)' })
  glassAnim.onfinish = () => {
    el.classList.remove('run')
    glassAnim = null
  }
}

function onTab(i) {
  emit('update:modelValue', props.tabs[i].key)
}

watch(() => props.modelValue, (to, from) => {
  if (to === from) return
  const fi = props.tabs.findIndex((t) => t.key === from)
  const ti = props.tabs.findIndex((t) => t.key === to)
  if (fi < 0 || ti < 0) return
  nextTick(() => playTransfer(fi, ti))
})

onUnmounted(() => {
  if (glassAnim) {
    glassAnim.onfinish = null
    glassAnim.cancel()
    glassAnim = null
  }
})
</script>
