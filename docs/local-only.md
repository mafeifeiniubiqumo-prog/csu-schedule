# 能全本地运行吗？

**能，除了两件事：教务系统本身、以及 Web Push 的送达通道。**

其余全部跑在你自己的机器上：进程、SQLite、Playwright 浏览器、前端产物、定时任务，没有任何第三方 SDK、CDN、统计或云端接口。

## 一张表说清

| 环节 | 在哪跑 | 要不要外网 |
|---|---|---|
| FastAPI 服务 | 你的机器 / 你的服务器 | 只要能被手机访问即可 |
| SQLite（`data/app.db`） | 本地文件 | ❌ |
| Playwright Chromium | 本地进程 | ❌ |
| 课表/成绩解析 | 本地纯函数 | ❌ |
| 作息时间 | 优先本地缓存；缓存 7 天 | 首次抓学校官网，之后 ❌ |
| 前端（Vue 产物） | 静态文件 / 你的 Nginx | ❌ 无 CDN、无字体外链 |
| 上课提醒（本地定时） | 服务端进程 | ❌ |
| **教务系统登录/抓取** | `csujwc.its.csu.edu.cn` | ✅ 必须 |
| **统一身份认证** | `ca.csu.edu.cn` | ✅ 必须 |
| **Web Push 送达** | 浏览器推送通道 | ✅ 必须（见下） |

## 为什么 Web Push 不能本地化

Web Push 的协议决定了消息要经过浏览器的推送服务：

- Chrome / Edge / Android WebView → **FCM**（Google）
- Firefox → **Mozilla autopush**
- Safari → **Apple APNs**

服务端用 VAPID 签名后，是把消息 POST 到上面这些端点，由它们再投递到手机。
这条链路开源项目没法替换（除非改用自建 UnifiedPush + 支持该协议的客户端）。

**如果你一点外网都不想走，三个选择：**

1. `ZONENAN_OFFLINE=1`：服务端完全不外联——作息只用缓存/内置值，推送直接跳过（返回 `OFFLINE`）。
   课表和成绩仍然要连教务系统，否则没有数据。
2. 关掉推送，只用「打开 App 看课表」。课表本身的抓取发生在你自己的服务端。
3. 换成原生 App 的**本地通知**（Capacitor LocalNotifications）：手机端自己算时间弹通知，
   完全不经过任何推送服务。要的话我可以加。

## 三种部署拓扑

### A. 校园网内全本地（推荐）

```
手机 ──Wi-Fi(校园网)──> 你自己的机器/NAS/树莓派 ──> 教务系统(校内可直连)
```

- 服务端 `ZONENAN_HOST=0.0.0.0`，手机访问 `http://<内网IP>:8000`
- 所有流量不出校园网；可以开 `ZONENAN_OFFLINE=1` 把学校官网作息也断掉（用缓存）
- 推送在纯内网环境用不了，改用 App 内查看 + 本地通知方案

### B. 公网小服务器（最省事）

- 只有「你的服务器 ↔ 学校教务」这一跳是外网
- 手机只连你的服务器
- 推送正常可用（经过 FCM/autopush）

### C. 完全断网（离线演示/答辩）

- 设 `ZONENAN_OFFLINE=1`
- 用已有的 `data/schedule.json`、`data/app.db` 展示
- 前端 PWA 有 Service Worker 缓存，断网也能看上次的课表

## 怎么自己验证

### 1. 代码级：扫一遍外联域名

```powershell
python scripts/check_local.py
```

输出会分三类：运行时允许（自己 + 学校）、仅文档、库内常量。
只要出现「意外的外联」就返回非 0。

### 2. 运行级：掐网实测

```powershell
# 断网后启动
$env:ZONENAN_OFFLINE="1"
python -m server
```

- `/clock` 应返回 `origin: offline-cache`（或 `offline-seed`），**不会去请求学校官网**
- `/push/test` 会返回错误 `OFFLINE`
- `/health` 正常

### 3. 网络级：看进程到底连了谁

Windows：

```powershell
Get-NetTCPConnection -OwningProcess (Get-Process python).Id |
  Select-Object RemoteAddress, RemotePort, State
```

或者在防火墙里直接给这个进程断外网，只留校园网网段，功能照样跑（推送除外）。

## 已经做到的「无外联」细节

- 前端没有 CDN：所有 JS/CSS 都打进 `dist/`，图标是本地 `icon.svg`
- 没有统计/监控 SDK：`check_local.py` 会扫源码和构建产物里的
  `google-analytics`、`sentry`、`umeng`、`bugly`、`cnzz`、`firebase` 等特征串
- 依赖里虽然带了个 `workbox-google-analytics` 包（vite-plugin-pwa 的传递依赖），
  但没被引入，`dist/sw.js` 与主包里都不含其代码
- 数据库是本机文件，没有云数据库
- 定时任务在进程内（asyncio），没有外部 cron 服务
- 头像/地图/天气这类第三方接口一个都没用
