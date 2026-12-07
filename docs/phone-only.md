# 只在手机上跑、不架服务器、数据不上传

**能做到。** 做法不是"把后端改小"，而是**把后端搬进 App 的 WebView**：
登录、抓取、解析、存储全在手机里完成，一台服务器都不需要。

## 为什么不能是"纯浏览器 PWA"

浏览器里 `fetch("http://csujwc.its.csu.edu.cn/...")` 会被 **CORS** 拦掉——
教务系统不会给任意网页开跨域白名单。所以纯网页版抓不了，必须有一个"页面自己在教务系统域内"的执行环境。

**WebView 就是这个环境**：让 WebView 打开教务系统（登录后），再往页面里注入脚本，
此时 `fetch` 是**同源请求**，不受 CORS 限制，还能带上 Cookie。

## 架构

```
┌────────────────────── 手机（唯一设备） ──────────────────────┐
│  App 主界面（Vue 或原生）                                     │
│     │                                                        │
│     ├─ InAppBrowser 打开 http://csujwc.its.csu.edu.cn/sso.jsp │
│     │     └─ 用户输学号密码（只进学校服务器）                  │
│     │                                                        │
│     ├─ loadstop 检测到落地 csujwc 首页                         │
│     │     └─ executeScript(注入 campus.js)                    │
│     │         └─ CSULocal.fetchAll()                          │
│     │             ├─ POST /jsxsd/xskb/xskb_list.do      课表   │
│     │             ├─ GET  /jsxsd/kbxx/getKbxx.do        补充   │
│     │             ├─ POST /jsxsd/xsks/xsksap_list       考试   │
│     │             ├─ POST /jsxsd/kscj/cjcx_list         成绩   │
│     │             └─ GET  /jsxsd/kscj/djkscj_list       等级   │
│     │                                                        │
│     └─ buildFromRaw() 解析 → localStorage 快照                │
│            └─ 本地通知定时弹上课提醒                           │
└──────────────────────────────────────────────────────────────┘
        ↑ 只有一个方向的外联：手机 → 学校教务系统
```

没有后端进程、没有数据库服务、没有对象存储、没有统计 SDK。

## 已经写好的代码

| 文件 | 作用 | 验证 |
|---|---|---|
| `app/src/core/campus.js` | 注入 WebView，同源抓 5 个接口 | `scripts/verify_inapp_fetch.py` |
| `app/src/core/parse.js` | 课表/考试/成绩/等级/学期/作息/GPA 解析 | `scripts/verify_core_js.mjs` |
| `app/src/core/localapi.js` | InAppBrowser 登录流程 + 组装快照 | 真机运行 |
| `app/src/core/localstore.js` | localStorage 快照读写/清理 | 随上一并验证 |
| `app/src/data.js` | 数据门面：server / local 两种模式 | `scripts/verify_local_mode.py` |
| `app/capacitor.config.json` | 打包配置（已放开明文流量给教务 http） | — |

## 验证结果（真实数据，不是 mock）

`python scripts/verify_inapp_fetch.py`：

```
[*] 注入页面: http://csujwc.its.csu.edu.cn/jsxsd/framework/xsMain.jsp
[*] campus.js 已注入，origin = http://csujwc.its.csu.edu.cn

[同源抓取结果]
   kb: 46417        ← 课表 HTML
   kbxx: 3261       ← 类 JSON 补充源
   exams: 2         ← 期末+期中
   grades: 14315    ← 成绩页
   levels: 13259    ← 等级考试页
   term: 2026-2027-1
   clockBlocks: 5

[手机端解析结果]
   courses: 22      ← 与服务器版完全一致
   remarks: 3
   exams: 1
   semester: 2026-2027-1
   monday: 20260907
```

`node scripts/verify_core_js.mjs`：JS 解析器对真实 fixture 逐项断言通过
（22 门课、3 条备注、高数周次 9-16、考试 2027-01-17 10:00-11:30 座 46、GPA 六模型）。

## 数据都落在哪

| 数据 | 位置 | 会不会上传 |
|---|---|---|
| 教务登录态 | WebView 的 Cookie（系统 WebView 沙箱） | ❌ |
| 课表/考试/成绩/GPA | `localStorage` 的 `zn_local_snapshot` | ❌ |
| 设置（提醒时间、GPA 算法） | `localStorage` | ❌ |
| 密码 | 只有登录那一刻在 WebView 里，不落任何存储 | ❌ |

退出登录时 `clearSnapshot()` 把整份快照删掉；WebView 的 `clearsessioncache` 一并清。

## 和服务器模式的取舍

| | 手机本地模式 | 服务器模式（现在的仓库） |
|---|---|---|
| 需要服务器 | ❌ 不需要 | ✅ 需要一台 |
| 数据在哪 | 只在手机 | 服务端有缓存 |
| 推送 | 本地通知（不经过 FCM） | Web Push（经过 FCM/autopush） |
| 多设备同步 | ❌ | ✅ |
| 抓取失败排查 | 难（手机上看日志） | 容易（`data/*.html`） |
| 后台自动刷新 | 受系统限制，需打开 App | ✅ 定时任务 |

两套可以共存：仓库里 `internal/` 是服务器版，`app/src/core/` 是本地版，
**同一份解析规则**（`parser.py` ↔ `parse.js`），测试互相校验。

## 已经接进界面了（不用改代码）

App 里有个「运行模式」开关（设置页顶部），两种模式共用同一套界面：

| 模式 | 数据来源 | 推送 |
|---|---|---|
| 服务器 | `internal/` 的 FastAPI | Web Push |
| **本机** | `app/src/core/` 的本地快照 | 本地通知（待接 Capacitor） |

- 登录页会跟着模式变：本机模式只显示「在本机登录（打开教务系统）」。
- 设置页可一键切换模式，切换后自动重载。
- 本机模式额外提供「导出快照 / 导入快照」，换手机用它搬数据，不经过任何服务器。
- `app/src/data.js` 是数据门面，界面层只认它；`server` 走 HTTP，`local` 走快照。

### 验证：本机模式完全不碰后端

`python scripts/verify_local_mode.py`（不需要启动后端，只需要 `vite preview`）：

```
[*] 快照已生成：22 门课 / 1 场考试 / 2026-2027-1 / 周一 20260907
[*] 本机模式渲染：当前第 13 周，课程块 12 个
[*] 考试条目 1
[*] 成绩页含等级考试卡片: True
[*] 设置页有运行模式卡: True
[*] /api 请求数: 0          ← 关键：一次后端请求都没有
✓ 本机模式通过：无后端、只吃本地快照
```

## 本地通知（已实现）

`app/src/core/notify.js` 把课表算成一串定时通知，交给 Capacitor 的 LocalNotifications：

1. 用 `firstMonday` + `weeks_list` 判断某天有没有这门课；
2. 用作息表把节次换成具体时刻；
3. 提前 N 分钟（默认 15）生成通知；
4. 一次排未来 3/7/14 天，`allowWhileIdle` 允许休眠唤醒投递；
5. 设置页可随时「重新排 / 关闭」，会先清空旧计划再排。

纯函数 `buildSchedule(snapshot, {from, days, advance})` 可以脱离真机测试：

```powershell
node scripts\verify_notify.mjs
```

实测输出（第 3 周，提前 15 分钟）：

```
2026/9/21 07:45  新媒体与社会  08:00-09:40 · A座124
2026/9/21 09:45  现代汉语（一） 10:00-11:40 · B座217
...
✓ 排到提醒 / 全部在未来 / 按时间升序 / 每条都在上课前 15 分钟
✓ 高数（9-16 周）第 3 周不排      ✓ 第 10 周排到了高数
✓ 转 Capacitor 格式条数一致       ✓ 允许休眠唤醒投递
```

局限：系统会限制后台排期数量，排太多可能被裁剪；打开 App 时建议重新排一次
（设置页里点「重新排」即可）。

## 打包成 App（Capacitor + Cordova 插件）

```bash
npm i @capacitor/core @capacitor/cli @capacitor/android
npx cap init 中南课表 com.example.zonenan --web-dir=dist
npx cap add android

# InAppBrowser 用来做登录 + 注入抓取
npm i cordova-plugin-inappbrowser
npx cap sync android

# 本地通知（替代 Web Push）
npm i @capacitor/local-notifications
```

关键点：

1. 把 `campus.js` 的源码**内联进包**（构建时 import 成字符串），
   InAppBrowser 里 `executeScript({code: src})` 用。
2. InAppBrowser 的 `loadstop` 里判断 URL 是否已落到 `csujwc.its.csu.edu.cn`。
3. 抓回来的数据只存在 App 自己的 WebView 里，**不要**再往任何接口上报。
4. 上课提醒用 `LocalNotifications.schedule()`，时间从快照的 `clock` + `courses` 算，
   一次排未来 7 天的，App 打开时续排。

## 还需要注意的两件事

1. **作息时间页在 `www.csu.edu.cn`，跨源抓不到。**
   现在用的是内置常量（2013 版，官网原文），跟真实作息一致；
   想让它也能自己更新，就让 InAppBrowser 再开一次官网作息页、在页面内抓一次（同源）。
   已把 `DEFAULT_CLOCK` 和抓取入口都留在 `campus.js` 里。
2. **后台刷新受系统限制。**
   纯本地方案没有服务器定时任务，出分提醒只能靠"打开 App 时顺手查一次",
   或者用 Android 的 WorkManager / iOS BGTaskScheduler（原生能力，需要写插件）。

## 一句话回答

> 只在手机跑、不设服务器、数据不上传：**可以**。
> 代价是没有多设备同步、推送改成本地通知、后台自动刷新要依赖系统调度。
