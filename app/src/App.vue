<template>
  <div class="app">
    <template v-if="!s.auth">
      <LoginView />
    </template>

    <template v-else>
      <main>
        <WeekGrid v-if="s.tab === 'week'" />
        <FunctionsView v-else-if="s.tab === 'functions'" />
        <SettingsView v-else />
      </main>

      <LiquidTabBar
        v-model="s.tab"
        :tabs="tabs"
        fixed
        label="主导航"
      />
    </template>

    <div v-if="s.busy" class="busy">{{ s.busy }}</div>
    <div v-if="s.toast" class="toast">{{ s.toast }}</div>
  </div>
</template>

<script setup>
import { onMounted } from 'vue'
import { s, bootstrap } from './state'
import { consumeWidgetTarget } from './core/widgetTarget'
import LiquidTabBar from './components/LiquidTabBar.vue'
import LoginView from './components/LoginView.vue'
import WeekGrid from './components/WeekGrid.vue'
import FunctionsView from './components/FunctionsView.vue'
import SettingsView from './components/SettingsView.vue'

const tabs = [
  {
    key: 'week', label: '课表',
    icon: 'M4 6.5h16v13H4z M8 3v4 M16 3v4 M4 10.5h16',
  },
  {
    key: 'functions', label: '功能',
    icon: 'M4 4h7v7H4z M13 4h7v7h-7z M4 13h7v7H4z M13 13h7v7h-7z',
  },
  {
    key: 'me', label: '设置',
    icon: 'M12 15.5a3.5 3.5 0 1 0 0-7 3.5 3.5 0 0 0 0 7z M19.4 15a1.7 1.7 0 0 0 .3 1.9l.1.1-2.8 2.8-.1-.1a1.7 1.7 0 0 0-1.9-.3 1.7 1.7 0 0 0-1 1.6v.2h-4v-.2a1.7 1.7 0 0 0-1-1.6 1.7 1.7 0 0 0-1.9.3l-.1.1L4.2 17l.1-.1a1.7 1.7 0 0 0 .3-1.9 1.7 1.7 0 0 0-1.6-1H3v-4h.2a1.7 1.7 0 0 0 1.6-1 1.7 1.7 0 0 0-.3-1.9L4.2 7 7 4.2l.1.1a1.7 1.7 0 0 0 1.9.3 1.7 1.7 0 0 0 1-1.6V3h4v.2a1.7 1.7 0 0 0 1 1.6 1.7 1.7 0 0 0 1.9-.3l.1-.1L19.8 7l-.1.1a1.7 1.7 0 0 0-.3 1.9 1.7 1.7 0 0 0 1.6 1H22v4h-.2a1.7 1.7 0 0 0-1.6 1z',
  },
]

onMounted(async () => {
  await bootstrap()
  await consumeWidgetTarget()
})
</script>
