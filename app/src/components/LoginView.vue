<template>
  <div class="login">
    <div class="hero">
      <div class="logo">课</div>
      <h1>中南小助手</h1>
      <p class="muted">全部在本机运行，数据不上传</p>
    </div>

    <div class="card">
      <div class="title" style="font-size: 15px">本机模式</div>
      <p class="muted" style="margin: 6px 0 12px">
        登录、抓取、解析、存储全在手机上完成；没有服务器，数据不出设备。
      </p>
      <button class="btn" :disabled="!!s.busy" @click="doLocalLogin">
        {{ s.busy || '在本机登录（打开教务系统）' }}
      </button>
      <p v-if="s.error" class="err">{{ s.error }}</p>
      <p class="muted" style="margin-top: 10px">
        第一次要在弹出的页面里登录一次；之后打开 App 直接看课表。
        密码只进学校服务器，本机不保存。
      </p>
    </div>

    <p class="muted" style="text-align: center">
      数据只存在本机 localStorage，退出即清空
    </p>
  </div>
</template>

<script setup>
import { s, loginLocal } from '../state'

async function doLocalLogin() {
  await loginLocal()
}
</script>

<style scoped>
.login { padding: 34px 16px; }
.hero { text-align: center; margin-bottom: 22px; }
.logo {
  width: 62px; height: 62px; border-radius: 18px; margin: 0 auto 12px;
  background: linear-gradient(135deg, #0b6bcb, #37a0f5); color: #fff;
  display: flex; align-items: center; justify-content: center;
  font-size: 28px; font-weight: 800;
}
h1 { margin: 0 0 6px; font-size: 22px; }
</style>
