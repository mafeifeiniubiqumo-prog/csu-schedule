# 中南小助手（原中南课表服务，仿 zonenan-server 结构）

统一身份认证（CAS，无验证码）→ 强智教务（jsxsd）→ 课表 JSON / CSV / ICS → App API。

**不用任何既定数据**：学期、开学日期、作息时间、课表，全部在每次登录时现抓。

## 目录

```
.
├─ server/                 进程入口：python -m server
├─ internal/
│  ├─ config.py            配置（全部可用 ZONENAN_* 环境变量覆盖）
│  ├─ api/
│  │  ├─ app.py            FastAPI 路由
│  │  ├─ models.py         出入参
│  │  ├─ security.py       HMAC 签名 token + 设备凭证
│  │  └─ devices.py        设备信任表（可撤销）
│  ├─ campus/
│  │  ├─ session.py        CAS 登录 + 教务接口调用
│  │  ├─ spider.py         抓取编排（同步 / 异步包装）
│  │  ├─ parser.py         课表 HTML 与 getKbxx 解析、学期与周次解析
│  │  └─ clock.py          作息时间抓取（学校官网）
│  ├─ calendar/exporter.py JSON / CSV / ICS
│  └─ store/db.py          SQLite（users / schedules / devices）
├─ cli.py                  命令行：probe / login / fetch / export / clock
├─ app/                    移动端客户端（Vue3 + Vite，PWA）
├─ tests/                  解析自测 + 浏览器端到端
├─ deploy/                 Dockerfile、compose.yml、.env.example
├─ docs/                   api.md、arch.md、deploy.md、app.md、screenshots/
└─ data/                   登录态、原始 HTML、导出产物（不入库）
```

## 快速开始

```powershell
python -m pip install -r requirements.txt
python -m playwright install chromium

# 一、先跑 CLI，确认链路通
python cli.py probe                     # 探测登录页 DOM（第一次建议跑）
python cli.py login --uid 学号           # 手动登录一次，存登录态
python cli.py fetch --uid 学号           # 抓课表 + 作息，自动学期/开学日期
python cli.py clock --force             # 只抓作息

# 二、起服务
$env:ZONENAN_SECRET="改成很长的随机串"
python -m server                        # http://127.0.0.1:8000/docs
```

结果落在 `data/`：`schedule.json` / `schedule.csv` / `schedule.ics` /
`kb_<学期>.html`（原始课表）/ `remarks.json`（实践课）/ `semester.json`。

## API 一览

| 方法 | 路径 | 说明 |
|---|---|---|
| POST | `/auth/campus-login` | 学号+密码+device_id → token + device_credential |
| POST | `/auth/restore` | 设备凭证换新 token（免密码） |
| GET | `/auth/me` | 当前账号状态 |
| GET | `/schedule?week=3` | 某周课表 + 节次时间表 |
| GET | `/schedule/all` | 全学期 |
| POST | `/schedule/refresh` | 重新抓（复用登录态） |
| GET | `/schedule/ics` | 下载日历 |
| GET | `/exams` | 期末考试安排（考场、座位号、时段） |
| GET | `/grades` | 有效成绩（含加权平均、总学分、不及格数、6 种算法 GPA） |
| GET | `/level-exams` | 等级考试成绩（四六级 / 计算机等级 / 普通话） |
| GET | `/clock?force=true` | 作息时间 |
| GET | `/health` | 健康检查 |

细节见 [docs/api.md](docs/api.md)。

## App（`app/`）

Vue 3 + Vite 的移动端课表，三屏：课表 / 功能 / 设置。「今日课程」整合在课表下方；课表可自行添加日程、切换是否显示周末，并在第几周下方显示该周日期区间；课程方块为半透明液态玻璃。功能页用横版按钮栏切换考试、成绩、专注（番茄钟）。底部 iOS 液态玻璃导航，顶部适配状态栏。支持桌面小组件（今日 / 本周）。
可装主屏（PWA），也能用 Capacitor 出 apk。**App 只有本机模式，没有服务器模式。**

![周课表](docs/screenshots/02_week.png)

> 截图只存在本地（`docs/screenshots/` 已被 gitignore），发布包里不会有。

```powershell
cd app
pnpm install
node node_modules\vite\bin\vite.js            # 5273
```

登录模型：首次点「在本机登录」，在 InAppBrowser 里输学号密码 → WebView 内同源抓取 → 快照只存本机。
密码不落任何存储。详见 [docs/phone-only.md](docs/phone-only.md)。

## 上课推送（Web Push）

服务端用 VAPID 直推，供原服务器部署/网页端使用；**手机 App 已移除服务器模式，不用这套**。App 内改用本地通知。

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/push/public-key` | 订阅用公钥（applicationServerKey） |
| POST | `/push/subscribe` | 保存订阅 + 提前分钟数 |
| POST | `/push/unsubscribe` | 退订 |
| GET | `/push/status` | 本账号已订阅几台设备 |
| POST | `/push/test` | 立刻发一条测试通知 |
| POST | `/push/grade-alerts` | 开/关出分提醒 |

调度器常驻两个循环：

- **上课提醒**（每 30 秒）：用课表 `weeks_list` 判本周有课、用抓来的作息算上课时刻，提前 N 分钟推。
- **出分提醒**（每 60 分钟，`ZONENAN_SCAN_MINUTES`）：用已保存的登录态重抓成绩，
  和 `grade_seen` 快照比对，新成绩/成绩变动就推；发过写 `push_log` 去重。

```powershell
python tests\test_reminder.py      # 提醒逻辑离线自测
```

## 只在手机上跑（不架服务器）

`app/src/core/` 是一套**纯客户端**实现：WebView 内同源抓取（campus.js）+ JS 解析（parse.js）
+ 本地存储（localstore.js），不需要任何后端进程，数据只留在手机上。

设置页顶部有「运行模式」开关，本机 / 服务器可随时切换，界面完全一样。

```powershell
python scripts\verify_inapp_fetch.py    # 注入真实页面，验证同源抓取 5 个接口
node scripts\verify_core_js.mjs         # JS 解析器对真实 HTML 逐项断言
python scripts\verify_local_mode.py     # 本机模式端到端（断言 0 次后端请求）
```

详见 [docs/phone-only.md](docs/phone-only.md)。

## 能全本地运行吗
能。除了**教务系统**（数据源）和**Web Push 送达通道**（Chrome→FCM / Firefox→autopush），
其余全部在你自己的机器上：进程、SQLite、Chromium、前端产物、定时任务，无 CDN、无统计 SDK。

```powershell
python scripts\check_local.py       # 扫一遍代码与构建产物的外联域名
$env:ZONENAN_OFFLINE="1"            # 完全离线：作息走缓存、推送跳过
python -m server
```

三种部署拓扑（校园网内全本地 / 公网小服务器 / 彻底断网）详见 [docs/local-only.md](docs/local-only.md)。

## 打 Android 包

工程已生成在 `app/android/`（Capacitor 9 + InAppBrowser + LocalNotifications），图标、权限、明文流量都配好了。

**已构建成功**：`release/zn-csu-debug.apk`（v2.13 / versionCode 24，应用名「中南小助手」，包名 `com.example.zonenan`，V2 签名）。
v2.13：缩小 2×4 字号（主栏 27→21sp、右边距 110→40dp、底部列表 13/11sp、缩放上限 1.5→1.2），修复有课时课程名显示不全；新增无课专用大标题，无课状态不再显示「下一节课」标签。
v2.12：小组件只显示当天课程，不再顺延到下一教学日。全天无课显示「今日无事」，有课但全部上完显示「今日已无课」（大标题 + 留白）；2×4 改为列表式格局，底部最多 4 节后续课程。
v2.11：裁掉小组件方形外框。素材裁切框收紧到圆角卡片边界，圆角外用 alpha 蒙版设为透明，桌面直接透出壁纸，不再有方框。
v2.10：修复底部课程名被挤没 + 底部行出框。底部名称与 meta 都改成权重分配（名称必留空间），无地点时只显示时间；主栏/底部改固定权重分完总高，底部不再跑出卡片；主栏课程名右边距收紧防截断。
v2.9：修复 2×2 小组件文字出框。真机截图显示课程名被挤成两行截断、时间地点看不到——原因是 v2.5 的自适应只按宽度算缩放，小米桌面给 2×2 分配较宽时 scale 被顶到 1.6，字号撑爆方形高度。改为按宽高更紧张的一边缩放，2×2 上限 1.15（2×4 仍 1.5）、基准字号下调、课程名强制单行、时间去掉空格、内边距收紧。
v2.8：真正修复小组件在 HyperOS 上「显示载入小部件时出现问题 / 显示不了」。通过真机 adb logcat 抓到根因：`InflateException: Error inflating class View: Unsupported view type in widget layout`——小米桌面的 Flutter 版 AppWidget host 不支持 RemoteViews 布局里的原生 `<View>` 控件（蓝色竖条），导致整个小组件 inflate 失败。修复：两个布局的 `<View>` 换成 `<ImageView>` + shape drawable，根 `FrameLayout` 换成 `LinearLayout`，现在只含 LinearLayout/TextView/ImageView 三种小米支持的控件。此前 v2.3/v2.4 改素材大小、requestCode、try-catch 都没用，因为错误发生在桌面进程 inflate 阶段，App 代码无法介入。
v2.7：真正根治「切到专注页后底部任务栏缩放/沉到页面底部」。用 Playwright + Edge 加载真实构建产物复现，确认任务栏在所有切换场景下位置尺寸恒定，但真机 WebView 的 `position:fixed` 在内容高度变化/定时器重排时会被错误重定位。根治方案：把底部任务栏从 `position:fixed` 改为 **flex 列布局的末项**——`.app` 用 `height:100dvh` + flex column + overflow hidden，`main` 设为 `flex:1; overflow-y:auto` 独立滚动，任务栏作为最后一个 flex 子项恒定在视口底部，全程零 fixed、零 transform；同时去掉 fixed 的 `translateX(-50%)` 居中、锁定 viewport 不可缩放、专注计时器只在秒变化时更新以减少重排。复现脚本 `scripts/repro_taskbar.mjs` 验证任务栏 y/h 恒定、专注页可独立滚动且任务栏始终可见。
v2.6：彻底修复专注页「界面可拖动 + 下方任务栏变大」（此前版本一直存在的 bug）。根因是任务栏用 `setPointerCapture` + pointer 拖拽实现手势切换，在 Capacitor WebView 里指针捕获不会正常释放，触摸事件被底部栏截获、`dragPx` 持续变化导致页面可拖动；叠加全局 `button:active` 与 `.lg-tab-content` 的 `scale()` 在 WebView 里 `:active` 卡住不回弹，造成任务栏被放大。修复：任务栏重写为纯点击切换，移除全部 pointer 事件 / pointer capture / dragging 状态；所有按压反馈改为纯颜色与亮度，去掉 transform scale；转移动画去掉 `fill:forwards` 避免 transform 残留；平板断点不再放大任务栏高度与图标；body/.app 加 `overflow-x:hidden` 兜底禁止横向拖动。液态切换动效保留（纯位移 + 淡入淡出 + 拉伸，只作用于装饰层）。
v2.5：增加自适应桌面尺寸，适配不同手机与平板。桌面小组件：两个 provider 加 `targetCellWidth/Height`（2×2 与 4×2）并把 `resizeMode` 改为可拖动，`WidgetViews.applySizing()` 按分配到的实际宽度（基准 2×2=110dp、2×4=250dp）动态缩放全部字号与容器内边距，钳制在 0.85～1.6 倍，标准尺寸保持原设计；App 界面：新增四档响应式断点（≤360px 窄屏压缩课表、≥700px 与 ≥1024px 平板放宽容器并放大课表/卡片/任务栏、横屏矮屏减留白）。多尺寸预览见 `release/widget_adaptive_sizes.png`。
v2.4：修复两个 bug——桌面小组件「显示载入小部件时出现问题」与专注页切换导致的下方任务栏缩放错乱。小组件侧：素材 PNG 从 1230×1235 缩到 717×720 / 1000×510（降低桌面进程 decode 压力）、点击 PendingIntent 的 requestCode 改为稳定非负整数（避免 HyperOS 上负 requestCode 抛异常）、渲染加 try-catch 降级空视图兜底；任务栏侧：`playTransfer` 在容器宽度为 0 时跳过动画、stretch 钳制为 ≥1 杜绝负缩放、动画结束清理 `fill:forwards` 残留、图标按压缩放收敛到 1.12 并锁定原点。
v2.3：桌面小组件按用户提供的 4 张素材重做，2×2 与 2×4 两种布局，外层卡片带高斯模糊背景并随系统深浅色自动切换；主栏与底部两节课程统一左对齐，去掉时间/地点前的图标，字体加大并严格控制在安全区内防止出框；底部课程填满素材高斯模糊区域，不添加人为分隔线。预览见 `release/widget_material_light.png` / `widget_material_dark.png`。
v2.2：课表网格表头的周一～周五（开启「显示周末」后含周六、周日）在星期下方显示当天具体日期（如 `9/7`），按开学第一周 + 当前周次推算，与顶部周次区间一致。
v2.1：2×2 与 4×4 桌面小组件按 HyperOS 极简规范重做——一张纯色画布（浅色 `#FFFFFF` / 深色 `#121212`），只用字号区分层级，去掉品牌栏、日期、卡片、边框、渐变和建筑背景；一级显示下一节 / 正在上的课程（名称、时间、地点、剩余时间），二级自然排列后续两节（4×4 显示四节）。计算逻辑覆盖正在上课、未开始、当天没课顺延到下一教学日、单双周、节假日、教务备注中的停课/调课、用户自定义临时日程；点击课程进详情、点击空白进当天课表。深浅色随系统 UI Mode 自动切换，无手动开关。设计预览见 `release/widget_preview_light.png` / `widget_preview_dark.png`。
v2.0：新增跟随手机系统的深色模式（CSS 变量 + 夜间状态栏）；功能页顶部改成与底部任务栏同款的液态玻璃胶囊导航，可滑动切换并带转移动效，点击进入考试/成绩/专注二级页面。
v1.9：桌面小组件现在同步显示用户自己添加的日程，2x2 今日和 4x4 本周都会显示，并以「自定·」前缀区分；添加/删除后立即刷新组件。
v1.8：换成用户提供的中南大学蓝色日历图标；应用名改「中南小助手」；课表新增自定义日程（添加/删除、周次范围解析）、周末显示开关、周次下方日期区间；课程方块改半透明液态玻璃；设置页删除「本机数据 / 桌面小组件 / 诊断信息」三块。
v1.7：按 [Xiaomi HyperOS 小部件设计规范](https://dev.mi.com/xiaomihyperos/documentation/detail?pId=1664) 重做桌面小组件：2x2「今日课表」（110dp）与 4x4「本周课表」（300x250dp），55px 圆角、42px 安全区、MiSans 字阶、40% 次要文字、深色模式与 TalkBack 描述；应用内新增任务栏切换时的液态玻璃转移动画（拉伸 → 挤压 → 融入）和按钮按压涟漪。
v1.6：底部任务栏与全部按钮按 [martin65536/liquid-glass-webgl](https://github.com/martin65536/liquid-glass-webgl) 的 LiquidBottomTabs / ButtonsContent 参数重做：64dp 胶囊容器 + 4dp 内边距 + 56dp 滑动指示器（可拖拽切换）、`#0088FF` / `#0091FF` 强调色、48dp 胶囊按钮与按压弹性。
v1.5：底部收成三页（课表 / 功能 / 设置）；今日并入课表下方；功能页横版按钮栏装考试、成绩、专注；专注页提供番茄钟、专注/休息时长、自动下一段、振动提醒与本机统计。
v1.4：顶部让出手机状态栏；底部导航按 GitHub 案例升级液态玻璃；仿 zonenan 加桌面小组件（今日 / 本周）。
v1.3：修好本地通知空数组报错；App 移除服务器模式，只保留本机模式；导航改到底部，iOS 液态玻璃风格。
v1.2 修复登录页一闪即关：严格判定教务首页、异步抓取结果改走 InAppBrowser 消息通道。
装在手机上时**默认就是本机模式**（不需要服务器），首次点「在本机登录」在弹窗里登录一次即可。

```powershell
python scripts\check_android.py        # 体检：清单/图标/插件/工具链
python scripts\fetch_gradle.py         # 网络差时：分块续传下 Gradle
$env:GRADLE_ZIP="C:\Android\gradle-9.8.2-bin.zip"
powershell -ExecutionPolicy Bypass -File scripts\build_apk.ps1
```

或用 Android Studio 直接打开 `app/android`。完整步骤（含签名、装到手机、踩坑）见
[docs/app-build.md](docs/app-build.md)。

## 打包（不含个人数据）

```powershell
python scripts\pack.py
```

产出 `release/zonenan-csu-*.zip`，并自动校验：`data/`、`state_*`、`*.db`、`*.pem`、
`deploy/.env`、截图、`node_modules` 一律排除；再对全文搜一遍敏感标记。

三层拦截：`.gitignore` / `.dockerignore` / `scripts/pack.py`。详见 [docs/packaging.md](docs/packaging.md)。

## 实测记录（中南大学 2026-2027-1，真实学号已隐去）

| 项目 | 结果 |
|---|---|
| CAS 登录 | 成功，无验证码，headless 一次通过 |
| 课表接口 | `/jsxsd/xskb/xskb_list.do`（不传学期=当前学期） |
| 补充源 | `/jsxsd/kbxx/getKbxx.do`（类 JSON，补漏用） |
| 解析 | 22 门课 + 3 条实践课备注 |
| 学期/开学 | 自动读出 `2026-2027-1`、第一周 `2026-09-06` 起、周一 `20260907` |
| 作息 | 官网实时抓：第1节 08:00-08:45 … 第10节 19:55-20:40 |
| 端到端 | login → me → schedule → restore → ics（181 个 VEVENT）全通 |
| 自测 | `python tests/test_parser.py` 全部通过 |

## 解析要点（中南的真实结构，别再踩一遍）

- 可见的 `div.kbcontent1` **没有教师**，真正数据在隐藏的 `div.kbcontent`。
- `div` 的 id 后缀 `-{星期}-{序号}`，1=周一 … 7=周日。
- 节次在同行的 `<th>1－2</th>`（全角减号）。
- 末尾 `备注:` + `td colspan=7` 是军训这类实践课，收进 `remarks`，别当课程。
- `getKbxx.do` 里 `xq = 星期 + 1`、`jc = 第几大节`；备注行的 `kcmc` 是长串，必须丢掉。

## 部署

```bash
cp deploy/.env.example deploy/.env    # 改 ZONENAN_SECRET
bash manage.sh start                  # docker compose 起来
```

详见 [docs/deploy.md](docs/deploy.md)。

## 已知约束

- 强智**同一浏览器只能登一个账号**：`data/state_<uid>.json` 按学号分文件。
- session 几十分钟不动就掉线，App 收到 400 就走重新登录。
- 密码不落库、不进日志；服务端只留 `storage_state`。
- 换密钥（`ZONENAN_SECRET`）会让所有 token 与设备凭证立刻失效。

## 下一步

1. App 用 `/auth/campus-login` → 存 token + device_credential 到安全存储。
2. 启动时先 `/auth/restore`，失败再让用户输密码。
3. 周课表页直接吃 `/schedule?week=N` 的 `courses` + `clock`，不需要本地再算时间。
4. 上课提醒用本地通知（客户端按 `clock` 自己算），不依赖推送服务。
