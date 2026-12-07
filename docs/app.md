# App 客户端

Vue 3 + Vite 写的移动端课表，浏览器可用、可装到主屏（PWA），后续用 Capacitor 直接出 apk / ipa。

## 目录

```
app/
├─ index.html
├─ vite.config.js          开发/预览的 /api 反代 + PWA 配置
├─ package.json
├─ pnpm-workspace.yaml     允许 esbuild 跑构建脚本
├─ public/icon.svg
└─ src/
   ├─ main.js
   ├─ App.vue              三个 tab：周课表 / 今日 / 设置
   ├─ api.js               token + 设备凭证存储、接口封装
   ├─ state.js             全局状态、周次推算、登录/恢复/刷新
   ├─ style.css
   └─ components/
      ├─ LoginView.vue     首次输入学号密码
      ├─ WeekGrid.vue      周课表网格 + 课程详情弹层
      ├─ TodayView.vue     今日课程 / 下一节
      └─ SettingsView.vue  账号、刷新、导出 ics、作息、退出
```

## 五个 tab

| tab | 内容 |
|---|---|
| 课表 | 周次切换、课程色块、详情弹层、实践课备注 |
| 今日 | 今天几节、下一节是哪门 |
| 考试 | 期末考试列表：日期、时段、考场、座位号、倒计时徽章 |
| 成绩 | 加权平均/总学分/课程数/不及格 + **6 种算法 GPA** + 等级考试成绩 + 按学期分组的成绩单 |
| 设置 | 账号、上课提醒、刷新、导出 ics、作息时间、退出 |

考试页、成绩页都是**进 tab 才请求**（`/exams`、`/grades`），不拖慢首屏；各自带「刷新」按钮重抓。

### 成绩页的 GPA

默认显示「标准 4.0（中南）」，下拉可切 6 种算法，选择记在 `localStorage.zn_gpa_model`：

| key | 名称 | 来源 |
|---|---|---|
| `standard4` | 标准 4.0（中南） | [izhx/CSU-GPA](https://github.com/izhx/CSU-GPA) |
| `pku4` | 北大算法 | 同上 |
| `pku_formula` | 北大公式 `4-3(100-S)²/1600` | 北大教务部规则 |
| `wes4` | WES 近似 | [Rafe-Mei/gpa-calculator-gui](https://github.com/Rafe-Mei/gpa-calculator-gui) |
| `uoft4` | UofT 4.0 | 同上 |
| `linear5` | 5.0 线性 `(S-50)/10` | 同上 |

全部学分加权，实现和自测在 [internal/gpa.py](../internal/gpa.py) 与 [tests/test_gpa.py](../tests/test_gpa.py)。

## 登录模型（照抄 zonenan-server 的思路）

1. 首次：`POST /auth/campus-login` 交学号+密码+device_id → 拿 `token` 和 `device_credential`。
2. `device_credential` 存本地，**密码不存**。
3. 之后每次打开：先 `POST /auth/restore` 用设备凭证换 token，换不到才回落到登录页。
4. 退出登录会清掉两者。

token 存 `localStorage`；打包成原生 App 时改成 Capacitor 的 SecureStorage / Keychain 即可。

## 上课提醒（Web Push）
设置页「上课提醒」卡片：

1. 选提前 5/10/15/20/30/60 分钟；
2. 点「开启提醒」→ 浏览器要通知权限 → `pushManager.subscribe` 拿到订阅 →
   `POST /push/subscribe` 存到服务端；
3. 之后由服务端到点推，**关掉页面也能收到**；
4. 「发一条测试通知」验证链路，`/push/test` 直达。
5. 「出分提醒」开关：教务出了新成绩/成绩变动时推给你，走 `/push/grade-alerts`。
   后台每 `ZONENAN_SCAN_MINUTES`（默认 60）分钟用已保存的登录态抓一次，不需要密码。

接收端是 `public/push-sw.js`，通过 `workbox.importScripts` 挂进生成的 Service Worker，
处理 `push` 与 `notificationclick`（点通知回到 App）。

## 本地开发

```powershell
cd app
$env:PATH = "C:\Program Files\nodejs;" + $env:PATH
pnpm install
node node_modules\vite\bin\vite.js            # 开发服务器 5273，/api 反代到 127.0.0.1:8015
```

后端另开一个窗口：

```powershell
cd ..
$env:ZONENAN_SECRET="dev-secret"; $env:ZONENAN_PORT="8015"; python -m server
```

> 端口用 8015 是因为本机 8000 被别的服务占了；`VITE_API_TARGET` 环境变量可改。

## 构建与预览

```powershell
node node_modules\vite\bin\vite.js build      # 产物在 dist/
node node_modules\vite\bin\vite.js preview    # 预览 5274（带同样的 /api 反代）
```

> 本机 pnpm 11 默认拦截 esbuild 的构建脚本，`pnpm run build` 会报
> `ERR_PNPM_IGNORED_BUILDS`。直接用 node 跑 vite 就行；或者在别的机器上
> `pnpm approve-builds` 放行 esbuild。

## 打包成原生 App（Capacitor）

```bash
npm i -D @capacitor/cli @capacitor/core @capacitor/android
npx cap init 中南课表 com.example.zonenan --web-dir=dist
node node_modules/vite/bin/vite.js build
npx cap add android
npx cap sync
npx cap open android        # Android Studio 里出 apk
```

注意两点：

- 生产环境把 `/api` 指到你的后端域名；`VITE_API_BASE=https://api.example.com` 也行。
- Android 9+ 默认禁明文 http，后端必须上 HTTPS，或在 `network_security_config.xml` 里放行测试域名。

## 端到端自测

```powershell
# 需要后端 8015 与 preview 5274 都在跑
$env:APP_URL="http://127.0.0.1:5274"; $env:CSU_PWD="你的密码"
python ..\tests\e2e_ui.py
```

脚本会用真浏览器走一遍：登录 → 周课表 → 点开课程详情 → 设置页 → 重新抓取，
截图落在 `tests/_out/`，控制台有新错误会打出来。
