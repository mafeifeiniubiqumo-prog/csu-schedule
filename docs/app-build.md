# 打 Android 包

工程已经生成好了：`app/android/`（Capacitor 9 + Cordova InAppBrowser + LocalNotifications）。
不用手写 Gradle，也不用改 Java。

## v2.13 改的表（缩小 2x4 字号 + 修复有课时课程名显示不全）

用户真机反馈「2x4 的字体太大了，有课的情况也显示不全」，同时无课截图暴露顶部仍挂着「下一节课」标签、大标题被截成「今日已...」。

| 症状 | 根因 | 做法 |
|---|---|---|
| 2x4 课程名显示不全 | 主栏 `widget_hero_name` 留了 `marginEnd=110dp` 给建筑，加上 27sp 大字号，可用宽度不够 | `marginEnd` 收到 40dp；字号 27→21sp |
| 无课大标题被截成「今日已...」 | 沿用主栏右边距限制 | 新增 `widget_empty_title`（两个布局都加，各 22 个 id 完全对应），`marginEnd=12dp`、21sp、占满整行 |
| 无课时仍显示「下一节课」标签 | `bindEmpty()` 只把文字换成无课文案，没动标签行 | `bindEmpty()` 隐藏 `widget_hero`/`hero_name`/`hero_time`/`hero_room`/`hero_status`，只显示大标题 + 留白；有课分支显式把这套控件恢复 VISIBLE、大标题 GONE |
| 底部 4 行字号偏大 | 沿用 v2.12 的 15/13sp | 课程名 13sp、时间地点 11sp；时间/地点主栏 16→14sp |
| 宽屏上字号又被放大 | weekly `maxScale=1.5`，21sp×1.5≈31.5sp 仍然过大 | weekly 缩放上限 1.5→1.2；`applySizing` 同步大标题字号并更新 weekly 基准为 14/21/14/13/11 |

版本：`versionCode 24` / `versionName 2.13`。验证：两个布局各 22 个 id、集合一致，XML 语法通过；aapt 2.13(24)；签名有效；已装真机确认版本。

## v2.12 改的表（只显示当天课程 + 2x4 改列表式）

用户要求：「只显示当天的课，若全部上完便直接显示今日已无课，若全天无课便显示今日无事，同时修改一下 2x4 的格局」。经确认：2x4 采用**列表式更多行**，无课状态用**大标题 + 留白**。

| 项 | 做法 |
|---|---|
| 不再顺延到下一教学日 | `timeline()` 删除原来「当天没课/上完 → 往后 14 天找下一教学日第一节」的循环；改为只取当天课程，`Timeline` 新增 `dayEmpty`（全天无课）与 `dayFinished`（有课但都上完）两个标记 |
| 两种无课文案 | `build()` 里主栏为空的分支：全天无课显示「今日无事」，有课但全部上完显示「今日已无课」；时间地点留空、底部后续课程全部隐藏 |
| 2x4 列表式 | `widget_large.xml` 新增 `widget_s3` / `widget_s4` 两行，底部最多显示 4 节后续课程；主栏权重 `1.25`、底部权重 `1`，底部内四行各 `0dp + weight=1` 平分，彻底防出框 |
| 2x4 字号收紧 | 4 行需要更小行高：`applySizing()` 的 weekly 基准从 label 15 / name 30 / meta 17 / sub 17/15 调到 14 / 27 / 16 / 15 / 13 |
| 名称不再被挤没 | 2x4 的 s1~s4 名称与 meta 都改 `0dp + weight`（name 1.2 / meta 1），meta `gravity=end` |
| 2x2 补齐 id | 2x2 只有两行，但代码统一引用 s3/s4 id；`widget_small.xml` 补上恒为 `visibility=gone`、高度 0dp 的 s3/s4，避免 `R.id` 缺失导致编译失败 |
| 清理死代码 | `DAY_SHORT` 随顺延逻辑删除后已无引用，移除 |

版本：`versionCode 23` / `versionName 2.12`。验证：两个布局 id 集合完全一致（各 21 个）；XML 语法校验通过；aapt 2.12(23)；签名有效。

## v2.11 改的表（裁掉小组件方形外框）

用户真机反馈「边框没有裁剪」：圆角卡片外面还有一圈方形浅色底色，看起来像多了一层方框。

| 项 | 做法 |
|---|---|
| 根因 | `scripts/make_widget_bg.py` 的裁切框 `(155,150,1385,1385)` 比卡片边界更宽，把卡片外的方形底色也裁了进来；素材四角是不透明的浅蓝，叠加到小组件方形区域就露出方框 |
| 收紧裁切 | 浅色素材实测卡片边界 x≈200~1335 / y≈210~1311，裁切框收紧到 `(205,210,1330,1315)`；wide 收到 `(80,60,1840,910)`；深浅色同一模板边界一致 |
| 圆角透明 | 裁切后用 `rounded_rectangle` 生成 alpha 蒙版（small 半径 10% 短边、wide 8.5%），四角设为透明，只保留圆角卡片；输出 RGBA PNG，桌面直接透出壁纸 |
| 预览 | `make_widget_previews.py` 重跑，`widget_material_light/dark.png` 已无方框 |

版本：`versionCode 22` / `versionName 2.11`。验证：aapt 2.11(22)；四角像素 alpha=0、中心 alpha=255；预览确认圆角完整无缺角。

## v2.10 改的表（修复底部课程名被挤没 + 底部行出框）

用户真机 v2.9 截图：底部只显示 `14:00-15:40 地点未填`（体育课名不见），且这行跑到浅蓝卡片外。

| 症状 | 根因 | 做法 |
|---|---|---|
| 底部课程名（体育）不显示 | `widget_s1_name` 用 `0dp + weight=1`，meta 用 `wrap_content`；`14:00-15:40  地点未填` 这种长文本先占满宽度，把名称挤成 0 宽 | name 与 meta 都改 `0dp + weight`（name 1.2 / meta 1），meta 加 `gravity=end`；两者按比例分配，名称必有空间 |
| 无地点时文字过长 | `roomText()` 无地点返回「地点未填」，白占字数 | `shortMeta()` 改为无地点只输出时间，有地点才拼 `时间 + 空格 + 地点` |
| 底部行跑出卡片 | 主栏 `weight=1`（wrap 内容）+ 底部 `wrap_content`，两者内容总高超过组件高度时底部被挤出 | `widget_small.xml` 重构为固定权重：主栏 `0dp + weight=2.3`，底部 `0dp + weight=1`；底部内部 s1/s2 各 `0dp + weight=1`，严格分完总高，绝不溢出 |
| 主栏课程名截断 | `layout_marginEnd=20dp` + 运行时 `pxEnd=14dp*scale` 吃掉名称宽度 | `marginEnd` 降到 6dp，`applySizing` 的 2×2 `pxEnd` 降到 6dp*scale |

版本：`versionCode 21` / `versionName 2.10`。真机截图确认底部 `体育（一） 14:00-15:40` 正常显示且回到卡片内。

## v2.9 改的表（修复真机 2×2 小组件文字出框）

用户真机截图显示 2×2 小组件课程名被挤成两行并截断、时间被截断、地点不可见。

| 症状 | 根因 | 做法 |
|---|---|---|
| 文字放大后溢出方形卡片 | v2.5 的 `applySizing()` 只按宽度算 scale；小米桌面给 2×2 分配较宽时 scale 被顶到上限 1.6，高度方向放不下 | 改为按宽高中**更紧张的一边**缩放：`scale = min(scaleW, scaleH)`，2×2 上限从 1.6 降到 1.15，下限 0.8 |
| 2×2 基准字号偏大 | 原 20sp 课程名在 110dp 方形里换行 | 基准字号全面下调：label 11 / name 18 / meta 11 / subName 11 / subMeta 9 |
| 课程名换行 | 多行文本被强制折行后 ellipsize 截断 | `widget_small.xml` 的 `widget_hero_name` 设 `maxLines="1"` + `ellipsize="end"` |
| 时间字符串过长 | `08:00 - 09:40` 带空格占宽 | `timeSpan()` 改为 `08:00-09:40` 无空格 |
| 内边距过宽挤压内容 | 2×2 上下左右留白挤占本就紧张的高度 | 收紧为 pxStart 14dp、pxTopMain 9dp、pxTopBottom 5dp、pxBottom 6dp（乘 scale × density） |
| 预览与真机不一致 | 预览脚本仍按旧字号绘制 | `make_widget_previews.py` 同步下调 2×2 字号与行距，时间改无空格格式 |

同步更新：`widgets` 版本 `versionCode 20` / `versionName 2.9`；`release/widget_material_light.png`、`release/widget_material_dark.png` 重新生成。
验证：aapt 2.9(20)；apksigner 签名有效；工程体检通过；安装到真机 `ba9681de` 确认 versionCode=20。

## v2.8 改的表（根治 HyperOS 小组件「载入小部件时出现问题」）

v2.4 的缩小素材 / PendingIntent requestCode / try-catch 都只是猜测，真机 logcat 抓到真正根因：

```text
[AppWidgetHostView][ERROR] Future error, appWidgetId=24:
InflateException: Error inflating class View: Unsupported view type in widget layout
```

| 根因 | 做法 |
|---|---|
| 小米 HyperOS 桌面的 Flutter AppWidget host 不支持 RemoteViews 布局里的原生 `<View>` 控件 | `widget_small.xml` / `widget_large.xml` 里的蓝色强调条 `<View>` 改成 `<ImageView>` + `android:src="@drawable/widget_accent"` + `scaleType="fitXY"` |
| 根容器 `FrameLayout` 在 RemoteViews 白名单边缘 | 两个布局根节点统一改成 `LinearLayout`，全布局只剩 `LinearLayout` / `TextView` / `ImageView` 三种受支持控件 |

验证：用户真机确认「添加了，但是显示有bug」，说明组件已能正常 inflate，载入失败问题解决；剩余为视觉出框问题，由 v2.9 处理。

## v2.7 改的表（根治切专注页后任务栏缩放/沉底）

用户第三次反馈同类问题，明确为「在功能页上方切换到专注的时候，下面任务栏就自己缩放到页面底部了」。前几版只改交互/按压效果都没解决，这次用真实浏览器复现 + 布局机制根治。

| 步骤 | 做法 |
|---|---|
| 复现 | 新增 `scripts/repro_taskbar.mjs`：全局 playwright + Edge，用 route 拦截把 `http://app.local/**` 映射到 `app/dist` 文件，注入本机快照绕过登录，进入功能页点专注，测量两个 `nav.lg-bar` 的 rect。结果：标准浏览器里位置恒定（y=770,h=64），说明是 WebView 特有的 `position:fixed` 重定位问题 |
| 根治布局 | 底部任务栏从 `position:fixed` 改为 **flex 列末项**：`.app{height:100dvh;min-height:100dvh;display:flex;flex-direction:column;overflow:hidden}`（`100vh` fallback）；`main{flex:1;min-height:0;overflow-y:auto}` 独立滚动；`.lg-tabbar{position:relative;flex:none;margin:0 auto calc(10px + safe-area)}`。任务栏恒定在视口底部，全程零 fixed、零 transform |
| 去掉 transform 居中 | 原 `left:50%; transform:translateX(-50%)` 改为 flex 流式居中，消除 fixed+transform 组合 |
| 锁定缩放 | `index.html` viewport 加 `maximum-scale=1, minimum-scale=1, user-scalable=no` |
| 减少重排 | 专注计时器 `update()` 只在秒数变化时更新 `remaining`，避免 250ms 高频重渲染 |
| 清理断点 | 移除各响应式断点里给 fixed 任务栏留的 `padding-bottom:calc(100px+...)` 与 `bottom` 覆盖，改为 `main` 统一 14px 底距 |

验证：aapt 2.7(18)；复现脚本确认任务栏 `position:relative`、`transform:none`，五个切换场景 y=770/h=64 恒定；专注页 `main` 可滚动（scrollHeight 1004 > clientHeight 770）且任务栏始终可见；截图 `release/repro_focus.png` 视觉正常；签名有效；工程体检通过。

## v2.6 改的表（彻底修复专注页任务栏放大 + 页面可拖动）

用户反馈此 bug 从更早版本就存在，只是之前没提。v2.4 的 `playTransfer` 守卫与 v2.5 的媒体查询都没触及真正根因。

| 症状 | 真正根因 | 做法 |
|---|---|---|
| 打开专注页后界面可以拖动 | `LiquidTabBar` 用 `setPointerCapture` + pointerdown/move/up 实现拖拽切换 tab；Capacitor WebView 中指针捕获不会随触摸抬起正常释放，事件被底部栏持续截获、`dragPx` 反复变化，表现为整页可拖动 | 组件重写为**纯点击切换**：删除全部 `@pointerdown/move/up/cancel`、`setPointerCapture`、`dragging`、`dragPx`、`onDown/onMove/onUp`、`suppressClick`、`pendingDragDx` |
| 下方任务栏变得很大 | 全局 `button:active{transform:scale(1.06)}` 与 `.lg-bar button:active .lg-tab-content{transform:scale(1.12)}` 在 WebView 中 `:active` 伪类常卡住不回弹，叠加 `.18s` transition，图标持续放大并把 flex 按钮撑开，视觉上整条任务栏变大、页面被撑出横向滚动 | 全局与任务栏按压反馈全部改为**纯颜色/亮度/透明度**，不用任何 transform scale；`.course:active` 也从 scale 改为仅 brightness |
| 转移动画可能残留 transform | `el.animate(..., {fill:'forwards'})` 让最后一帧 transform 永久保留 | 去掉 `fill:'forwards'`，动画结束自然回到 CSS `opacity:0`；`onfinish` 清理动画对象 |
| 页面横向溢出 | 装饰元素的 scale/伪元素可能撑出视口，fixed + translateX 任务栏随之滚动 | `body` 与 `.app` 加 `overflow-x:hidden` 兜底 |
| 平板下任务栏偏大 | v2.5 媒体查询放大了 `.lg-bar{height:70px}` 与图标尺寸 | 移除这些放大规则，任务栏尺寸全断点固定，只放宽宽度 |

验证：aapt 2.6(17)；包内 JS `setPointerCapture`/`pointerdown`/`dragging`/`dragPx` 均为 0；包内 CSS 无 `lg-bar.dragging`、`button:active{transform:none` 存在 2 处、`overflow-x:hidden` 2 处；签名有效；工程体检通过。

## v2.5 改的表（自适应桌面尺寸，适配手机与平板）

| 层面 | 做法 |
|---|---|
| 小组件尺寸声明 | `widget_today_info.xml` / `widget_weekly_info.xml` 加 `targetCellWidth/Height`（2×2 与 4×2，Android 12+），`resizeMode` 从 `none` 改为 `horizontal|vertical`，保留 minWidth/Height 兼容低版本 |
| 小组件动态缩放 | `WidgetViews.applySizing()` 读 `OPTION_APPWIDGET_MIN_WIDTH`，以 2×2=110dp、2×4=250dp 为基准算 scale，钳制 [0.85, 1.6]；用 `setTextViewTextSize` 缩放标题/课程名/时间/地点/两行后续课程字号，`setViewPadding` 缩放上下容器内边距（dp→px） |
| 布局支撑 | 两个布局给主栏、底部栏、标签加 `widget_padtop` / `widget_bottom` / `widget_hero_label` id 供运行时操作；maxLines + ellipsize 保持防出框 |
| App 响应式 | `style.css` 增四档断点：≤360px 窄屏压缩课表字号/间距；≥700px、≥1024px 平板逐级放宽 `.app`（900/1100px）、放大课表格/课程名/卡片/任务栏；横屏矮屏减上下留白。课表列数仍由 `visibleDays` 的 1fr 自动伸缩 |
| 预览 | `release/widget_adaptive_sizes.png` 展示 100/110/200dp（2×2）与 250/400dp（2×4）五种尺寸下的缩放效果 |

验证：aapt 2.5(16)；xmltree 确认 `resizeMode=0x3`、`targetCellWidth/Height`=2/2 与 4/2；DEX 含 `applySizing`/`setTextViewTextSize`/`setViewPadding`；CSS 四个断点均进包；Node 校验缩放曲线 0.91×~1.6× 合理；签名有效；工程体检通过。

## v2.4 改的表（修复小组件载入报错 + 专注页任务栏缩放）

| 问题 | 根因 | 做法 |
|---|---|---|
| 桌面小组件「显示载入小部件时出现问题」 | 素材 PNG 1230×1235 / 1570×800 在 drawable-nodpi 下被桌面进程整张 decode，HyperOS 上 inflate 失败；点击 PendingIntent 的 `requestCode = id + key.hashCode()` 可能为负，部分 ROM 直接抛异常 | `scripts/make_widget_bg.py` 加 `thumbnail()` 缩到 717×720 / 1000×510；`openApp()` 用 `hero/s1/s2/blank → 1/2/3/0` 枚举映射生成稳定非负 requestCode |
| 小组件渲染一处异常拖垮整个组件 | `WidgetViews.build()` 抛异常时 `updateAppWidget` 不执行，桌面显示错误占位 | `WidgetViews.update()` 全程 try-catch，异常时降级为 `bindEmpty` 空视图；`updateAppWidget` 也包 try-catch |
| 切到专注页时下方任务栏缩放错乱 | `LiquidTabBar.playTransfer()` 在页面切换瞬间 `clientWidth=0`，`w=(0-8)/3` 为负 → stretch 负数 → `scale(负值)`；`fill:'forwards'` 让错误 transform 永久残留 | 加 `cw <= tabs*8` 与 `!(w>0)` 守卫跳过动画；`stretch = Math.max(1, Math.min(1.75, ...))` 钳制；`onfinish` 清理动画与 `run` class；`onUnmounted` 兜底清理 |
| 图标切页后卡在放大态 | `.lg-bar button:active .lg-tab-content` 的 `scale(1.2)` 在 `:active` 残留时放大整个任务栏 | 缩放收敛到 1.12 并锁定 `transform-origin: center` |

验证：aapt 2.4(15)；签名有效；包内 4 张素材齐全；DEX 含空视图兜底文案；JS 含 `clientWidth`/`onfinish` 守卫；单元校验异常宽度不产生负 scale；工程体检通过。

## v2.3 改的表（按用户素材重做 2×2 / 2×4 小组件）

| 项 | 做法 |
|---|---|
| 需求 | 放弃上一版纯色画布，仅用用户提供的 4 张素材重新实现效果图；2×2 与 2×4 两种布局，浅深两套 |
| 素材 | `scripts/make_widget_bg.py` 裁掉素材外圈与「豆包AI生成」水印，输出 `drawable-nodpi/widget_bg_{small,wide}.png` 与 `drawable-night-nodpi/` 同名文件，随系统 UI Mode 自动切换 |
| 2×2 (`widget_small.xml`) | 主栏：蓝条 + 下一节课 + 课程名 + 时间 + 地点；底部高斯模糊区域放两节后续课程，左右安全边距 18dp，时间/地点无图标、与标题左对齐 |
| 2×4 (`widget_large.xml`) | 主栏：蓝条 + 下一节课 + 课程名 + 时间 + 地点（时间地点分两行）；底部后续课程名左对齐、时间地点右对齐成列，左右安全边距 32dp，去掉纯色雾层直接用素材高斯模糊底区 |
| 数据 | `WidgetViews.java` 保留真实课表数据、`customEvents` 合并、单双周/节假日/停课调课、下一节课计算与点击目标回传；时间与地点按效果图恢复显示 |
| 预览 | `scripts/make_widget_previews.py` 生成 `release/widget_material_light.png` / `release/widget_material_dark.png` |

## v2.2 改的表（课表表头显示日期）

| 项 | 做法 |
|---|---|
| 需求 | 「添加日程」按钮下方的周一～周五表头也要显示日期 |
| 实现 | `WeekGrid.vue` 复用 `fromYmd(s.firstMonday)` 与 `s.week`，新增 `dayDate(day)` 返回 `M/D`；表头改为星期 + 日期两行 |
| 样式 | `style.css` 的 `.gh` 改纵向 flex，新增 `.gh .dt`（9px、400 字重、85% 透明度），今天那一列仍用品牌色 |
| 覆盖 | 开启「显示周末」后周六、周日同样显示日期；无 `firstMonday` 时不显示日期，不影响原有布局 |

## v2.1 改的表（2×2 / 4×4 极简小组件）

用户要求推翻液态玻璃多卡片方案，按 [HyperOS 小部件规范](https://dev.mi.com/xiaomihyperos/documentation/detail?pId=1664) 改成「一张画布 + 字号层级」。

| 项 | 做法 |
|---|---|
| 技术栈选择 | 现有工程是 Java + RemoteViews，不是 Kotlin/Compose。直接新增 Glance 需要引入 Kotlin/Compose 并迁移两个 Provider，属于用户不允许的整体重构；保留 RemoteViews，用原生配置限定符完成深浅色适配，功能等价 |
| 画布 | `drawable/widget_bg.xml` 只有 `solid @color/widget_bg` + 16dp 圆角；无渐变、描边、分区、图标、品牌栏、日期、星期 |
| 颜色 | `values/colors.xml` = `#FFFFFF` / `#171717` / `#666666`；`values-night/colors.xml` = `#121212` / `#FFFFFF` / `#A6A6A6`；Manifest 已含 `uiMode`，系统切换主题即自动换色，无手动开关 |
| 字号 | 2×2：课程名 22/24sp、时间地点 13sp、状态 12sp、后续课程名 16sp、元信息 11sp；4×4：26 / 15 / 13 / 17 / 12sp。`sp` 跟随系统字体缩放，`maxLines + ellipsize` 防溢出 |
| 数据 | 全部来自 `WidgetData` 里的本机快照；`customEvents` 合并进 `courses`，用户自己加的日程同样参与排序和显示 |
| 下一节计算 | 优先正在进行的课并标注剩余分钟；其次未开始的最近一节；都上完则顺延下一教学日；完全无课显示「暂无课程」 |
| 特殊周次 | `weeks_list` 是展开后的周次数组，天然支持单双周；`holidays` 数组按 `yyyyMMdd` 跳过节假日；教务 `remarks` 含「停课」过滤、含「调课」标注 |
| 点击 | hero / s1…s4 → 课程详情；空白 → 当天课表。`WidgetViews` 把目标写进 SharedPreferences，Intent 带 key，`WidgetBridge.consumeTarget()` 回传，App.vue 读取后 `loadWeek()` 并打开详情弹层 |
| 刷新 | `updatePeriodMillis=1800000`（30 分钟）系统刷新；增删日程、登录、同步时原生插件主动 `refreshAll()` |
| 预览图 | `scripts/make_widget_previews.py` 生成 `release/widget_preview_light.png` / `widget_preview_dark.png`，为设计示意而非真机截图 |

## v2.0 改的表（深色模式 / 功能页同款胶囊导航）

| 项 | 做法 |
|---|---|
| 深色模式 | `:root` 的 `--bg/--card/--line/--text/--muted/--brand` 在 `@media (prefers-color-scheme: dark)` 下整体换深色；补齐网格、输入框、弹层、Toast、忙碌遮罩、成绩文字等硬编码浅色底 |
| 系统联动 | `AndroidManifest.xml` 的 `configChanges` 已含 `uiMode`；新增 `res/values-night/styles.xml`，状态栏/导航栏改 `#0d121b`，`windowLightStatusBar=false` |
| 功能页导航 | 抽出 `LiquidTabBar.vue`，底部任务栏与功能页顶部导航共用：64dp 胶囊、4dp padding、56dp 滑动指示器、拖拽吸附、液态玻璃转移动效；功能页点击切换考试/成绩/专注二级页面并记住选择 |
| 样式去重 | 全局 `.lg-bar` 承载通用胶囊样式，`.lg-tabbar` 只负责底部固定定位，`.func-bar` 负责页内横栏；按钮/指示器/转移动画共用 |
| 版本 | `versionCode 11` / `versionName 2.0` |

## v1.9 改的表（小组件显示自定义日程）

| 项 | 做法 |
|---|---|
| 数据同步 | `data.syncWidget()` 读取 `zn_custom_events`，与本机教务快照合并成 `{ ...snapshot, customEvents }` 后通过 `WidgetBridge` 写入 SharedPreferences |
| 原生合并 | `WidgetViews.loadSnapshot()` 把 `customEvents` 逐条复制进 `courses`，打上 `custom=true`；`dayLessons` / `weekLessons` 无需改动即可读到 |
| 显示区分 | 自定义日程名称加前缀「自定·」，2x2 今日课数与下一节、4x4 本周课程数与明细都包含 |
| 刷新时机 | `addEvent` / `removeEvent` 在 `loadWeek` 后 `await data.syncWidget()`，应用启动时 `bootstrap` 也会同步一次 |
| 版本 | `versionCode 10` / `versionName 1.9` |

## v1.8 改的表（图标 / 应用名 / 日程编辑 / 周末开关）

| 项 | 做法 |
|---|---|
| 图标 | 用用户提供的「中南大学日程蓝色图标」重造五套 mipmap 启动图与自适应图标前景，源图存 `app/assets/icon-source.jpg`，`scripts/make_android_icons.py` 自动裁白边并生成；自适应背景色取自图标深蓝 `#023a99` |
| 应用名 | `strings.xml` 的 `app_name` / `title_activity_main` 改「中南小助手」，同步 `index.html`、登录页、小组件标题与清单 label |
| 自定义日程 | `state.js` 新增 `zn_custom_events` 本地存储、`parseWeeks`（支持 `1-16`、`1,3,5`）、`addEvent` / `removeEvent`；`loadWeek()` 把当前周的自定义日程合并进 `s.courses`，今日模块同步可见 |
| 编辑入口 | `WeekGrid.vue` 顶部工具条「＋ 添加日程」打开底部弹层，填名称/星期/节次/周次/地点/备注；弹层内列出已有日程并可删除 |
| 周末开关 | `s.showWeekend` + `zn_show_weekend` 持久化，网格按 `visibleDays` 动态改成 5 列或 7 列 |
| 日期区间 | 根据 `firstMonday` 与当前周计算周一到周日日期，显示在「第 N 周」下方 |
| 课程方块 | `PALETTE` 改半透明 rgba，`.course` 加 `blur(8px) saturate(1.5)`、白色内高光、外阴影、文字阴影；自定义日程用虚线描边区分 |
| 设置页精简 | 删除「本机数据」「桌面小组件」「诊断信息」三张卡，清理对应脚本逻辑 |
| 版本 | `versionCode 9` / `versionName 1.8` |

## v1.7 改的表（HyperOS 小组件 / 液态玻璃转场）

按 [Xiaomi HyperOS 小部件设计规范](https://dev.mi.com/xiaomihyperos/documentation/detail?pId=1664) 与技术规范（pId=1584）重做：

| 项 | 做法 |
|---|---|
| 尺寸 | 今日课表 = 2x2（`minWidth/minHeight = 110dp`）；本周课表 = 4x4（`minWidth = 300dp`、`minHeight = 250dp`）；`resizeMode=none`，固定为这两种主要尺寸 |
| 圆角 | `widget_bg.xml` 圆角 20dp（1080p 55px ≈ 20dp），系统再统一裁切；内容安全区 16dp（1080p 42px ≈ 15dp） |
| 2x2 信息 | 品牌 + 日期（40% 次要色）、大号今日课数（主色 Demibold）、周次、下一节课、点击提示；整块点击打开课表，不放按钮 |
| 4x4 信息 | 标题 + 周次、学期副标题、上一周/本周/下一周/刷新四个按钮、7 天课程数胶囊（当天高亮）、最多 6 条课程明细 + 溢出提示；每块都有 `contentDescription` |
| 深色模式 | `values/colors.xml` + `values-night/colors.xml`，浅色蓝渐变 / 深色蓝黑渐变，主文字白色，次文字 40% 白 |
| 禁止项 | 小组件内无滑动、无文字输入；无内容/未登录有占位文案 |
| 应用内动效 | `App.vue` 用 Web Animations API 在 tab 切换时生成临时 `.lg-transfer` 玻璃块：起点 → 中点 `scaleX(1.75) scaleY(.82)` 拉伸 → 终点前 `scale(1.18,1.08)` 挤压 → 融入并淡出；`.lg-transfer::before` 扫光，按钮新增 `lg-ripple` 按压涟漪 |
| 版本 | `versionCode 8` / `versionName 1.7` |

小组件文件：`res/layout/widget_small.xml`、`widget_large.xml`、`widget_day_cell.xml`、`widget_row.xml`，
`res/xml/widget_today_info.xml`、`widget_weekly_info.xml`，
`res/drawable/widget_bg.xml`、`widget_day_today.xml`、`widget_day_normal.xml`、`widget_action_bg.xml`，
`res/values/colors.xml`、`res/values-night/colors.xml`，`WidgetViews.java` 按尺寸分别渲染。

## v1.6 改的表（liquid-glass-webgl 任务栏 / 按钮）

参照 [martin65536/liquid-glass-webgl](https://github.com/martin65536/liquid-glass-webgl)（AGPL-3.0，设计源自 Kyant/AndroidLiquidGlass）的 `catalog/build-bottom-tabs.ts`、`build-buttons.ts`、`constants.ts`、`palettes.ts`，把它的视觉参数与交互移植到 Vue/CSS，而不是直接引入 React/WebGL 渲染器。

| 项 | 移植值 / 做法 |
|---|---|
| 底部容器 | 64dp 高、胶囊圆角 32dp、四边 4dp padding、背景 `rgba(250,250,250,.4)` / 深色 `rgba(18,18,18,.4)`、`blur(8px) saturate(1.5)`、0.5px 白色高光、`0 4px 24px rgba(0,0,0,.1)` |
| 选中指示器 | 56dp 胶囊，`(容器宽 - 8) / 项数`，静止无外阴影，按下出现 `Shadow.Default` 与内阴影；用 `translateX(index * 100% + dragPx)` 跟随手指，松手吸附最近项（对应 `endTabDrag` 的 snap） |
| 标签内容 | 28dp 图标 + 12sp 文字，常态黑/白，选中由蓝色表面色透出（`#0088FF` / 深色 `#0091FF`）；按压 `scale = lerp(1, 1.2, pressProgress)` |
| 按钮 | 48dp 胶囊、左右 16dp padding、15sp 文字、`blur(2px) saturate(1.5)`、Highlight.Default（白 0.5 / 0.5dp）、Shadow.Default（24dp / 0.1 / offsetY 4dp）；四种变体：透明、表面（白 0.3）、蓝色 `#0088FF`、橙色 `#FF8D28` |
| 覆盖范围 | 底部导航、功能栏、周切换箭头、刷新/同步小按钮、专注页模式/步进/预设/次要按钮、登录与设置页主按钮、弹层按钮 |
| 版本 | `versionCode 7` / `versionName 1.6` |

## v1.5 改的表（三页导航 / 功能栏 / 专注）

| 项 | 做法 |
|---|---|
| 五页底部导航太挤 | `App.vue` 的 tabs 收成 `week / functions / me` 三项；删除 `today / exam / grade` 顶层入口 |
| 今日页面合并 | `WeekGrid.vue` 在周课表和备注之后渲染 `TodayView`，加「今日课程」小标题；`TodayView.vue` 本体不改动 |
| 功能页 | 新增 `FunctionsView.vue`，横版按钮栏（考试 / 成绩 / 专注），复用 `ExamsView.vue`、`GradesView.vue`，选中项存 `zn_func_tab` |
| 专注页 | 新增 `FocusView.vue`：SVG 进度环 + 倒计时，专注/短休息/长休息三模式，时长步进与预设（15/25/45/60、3/5/10/15），自动下一段、结束振动，今日番茄/今日专注分钟/累计番茄存 `zn_focus_stats`，按时间戳计时避免后台被节流后走偏 |
| 版本 | `versionCode 6` / `versionName 1.5` |

## v1.4 改的表（状态栏 / 液态玻璃 / 小组件）

| 项 | 做法 |
|---|---|
| 顶部被状态栏压住 | 删掉 `MainActivity` 里的 `EdgeToEdge.enable(this)`，主题加 `android:fitsSystemWindows=true`；CSS 用 `@supports` 加 `env(safe-area-inset-top)` |
| 底部液态玻璃 | 参考 GitHub `kokokoko0825/diary` 的 `.glass-tab-bar`：`blur(40px) saturate(2.2)`、半透明底、白色描边、双层阴影、内高光 |
| 桌面小组件 | 仿 `Furinar/zonenan-server` 的 today / weekly、small / medium / large、auto / manual 语义，做原生 AppWidget；JS 通过 `WidgetBridge` 把本机快照写进 SharedPreferences，组件只读本机、不联网 |

小组件文件：`app/src/main/java/com/example/zonenan/{WidgetData,WidgetBridgePlugin,WidgetViews,BaseWidgetProvider,TodayWidgetProvider,WeeklyWidgetProvider}.java`、
`res/layout/widget_card.xml`、`res/layout/widget_row.xml`、`res/drawable/widget_bg.xml`、
`res/xml/widget_today_info.xml`、`res/xml/widget_weekly_info.xml`。

## v1.3 修的问题（通知 / 模式 / 导航）

| 现象 | 根因 | 修复 |
|---|---|---|
| 点「开启本地提醒」报 `Must provide a notifications array as the notifications option.` | Capacitor 9 的 `cancel({ notifications: [] })` 不接受空数组 | 有待发通知才按 id `cancel()`，没有就直接跳过或 `cancelAll()` |
| App 里还有服务器模式 | 前端保留双模式、token、Web Push、设备凭证等代码 | 删除 `api.js`，前端统一为纯本机模式；ICS 改由本机快照生成 |
| 任务栏在顶部 | 原 `.top/.seg` 顶部分段控件 | 改到底部固定导航，毛玻璃 + 高光 + 弹性按压的 iOS 液态玻璃风格，适配安全区 |

## v1.2 修的问题（点登录，网页一闪就关）

| 现象 | 根因 | 修复 |
|---|---|---|
| 点「在本机登录」后登录页一闪就关 | `loadstop` 用正则匹配整条 URL，CAS 登录页 `service=` 参数里带 `csujwc.its.csu.edu.cn`，被误判为「已登录」，随即抓取失败并关闭页面 | 改用 `new URL()` 严格判定 `hostname === csujwc.its.csu.edu.cn` 且路径以 `/jsxsd/` 开头 |
| 即便进了教务首页也秒关 | `executeScript` 回调用 `JSON.stringify([eval(code)])` 传异步结果，`Promise` 被序列化成 `{}`，被当成失败 | 注入脚本抓取完成后走 `cordova_iab.postMessage`，App 监听 `message` 事件取结果；另留 `window.__CSU_FETCH_RESULT__` 轮询兜底 |
| 认证页资源报错也会误关页面 | `loaderror` 一触发就 `finish(fail)`，资源级错误也算致命 | 抓取未开始前只提示，不关闭登录页 |

## v1.1 修的问题（手机上「填完账号没反应」）

| 现象 | 根因 | 修复 |
|---|---|---|
| 手机上填学号密码点登录没反应 | 默认是**服务器模式**，手机里没有后端，请求 `/api/auth/campus-login` 直接失败 | 原生环境启动时默认切到**本机模式**；万一还停在服务器模式，登录页会显示黄色提示卡和一键切换 |
| 本机模式点登录也失败 | `window.__CSU_LOCAL_SOURCE__` 从没被赋值——campus.js 只是放在 `src/core/`，没打进包 | `main.js` 用 `import campusSource from './core/campus.js?raw'` 把源码内联进 bundle，并赋给全局 |
| 失败时看不出原因 | 流程没有状态提示、异常被吞 | 每一步显示状态（打开认证页 → 输密码 → 抓取 → 解析），3 分钟超时、取消登录都会给出明确提示 |
| 排查困难 | 手机上拿不到日志 | 设置页底部新增「诊断信息」卡：模式、原生环境、平台、cordova、InAppBrowser、快照、最近错误 |

已在 APK 里核对：`assets/public/assets/*.js` 内含 `CSULocal` 与 `fetchAll` 字样，确认注入脚本确实打包进去了。

## 已构建成功的记录

| 项 | 值 |
|---|---|
| 产物 | `app/android/app/build/outputs/apk/debug/app-debug.apk` |
| 大小 | 4.5 MB |
| 包名 / 版本 | `com.example.zonenan` / 2.0 (11)，应用名「中南小助手」 |
| 应用名 | 中南课表 |
| minSdk / targetSdk | 26 / 37 |
| 签名 | V2（Android Debug 证书，可直接装） |
| 权限 | INTERNET、POST_NOTIFICATIONS、SCHEDULE_EXACT_ALARM、RECEIVE_BOOT_COMPLETED、WAKE_LOCK |
| 内含 | `assets/public/*`（web 产物 2 个 chunk + index.html）、9 个 dex |
| 构建命令 | `scripts\build_apk.ps1` + `$env:GRADLE_ZIP`（本地 gradle-9.8.2） |

已验证：`aapt2 dump badging` 正常、`apksigner verify --print-certs` 通过、
`assets/public/index.html` 在包里。

## 本机已完成的准备

| 项 | 状态 |
|---|---|
| Android SDK | ✅ `C:\Android\sdk`：`platforms;android-37.2`、`build-tools;37.0.0`、`platform-tools` |
| Gradle 发行包 | ✅ `C:\Android\gradle-9.8.2-bin.zip`（144.6 MB，分块续传下来的） |
| JDK | ✅ 用 Android Studio 自带 jbr |
| `android/local.properties` | ✅ `sdk.dir=C:\\Android\\sdk` |
| `variables.gradle` | ✅ `compileSdk 37` / `targetSdk 36`（37 是依赖要求的底线） |

> 注意：`variables.gradle` 千万别用 PowerShell 5.1 的 `Set-Content -Encoding utf8` 改，
> 它会写 BOM，Gradle 报 `Unexpected character: '\ufeff'`。用编辑器或 write 工具存成无 BOM UTF-8。

## 复现构建

```powershell
$env:GRADLE_ZIP="C:\Android\gradle-9.8.2-bin.zip"
powershell -ExecutionPolicy Bypass -File scripts\build_apk.ps1
```

脚本会：设 `JAVA_HOME`/`ANDROID_HOME` → 把 wrapper 指向本地 Gradle → `vite build` →
`cap sync` → `gradlew assembleDebug` → 打印 APK 路径。

装到手机：

```powershell
adb install -r release\zn-csu-debug.apk
```

没装 platform-tools 的话，把 apk 拷进手机点安装（允许未知来源）也行。

## 网络差时的 Gradle

```powershell
python scripts\fetch_gradle.py      # 2MB 分块 + 每块重试，专治连接被 reset
```

它会挨个试 `downloads.gradle.org` / `services.gradle.org` / 华为云 / 腾讯云，
下完自动 `zipfile` 校验。本机就是用它下完的（单连接 curl 反复中断，分块才成）。

## 先体检

```powershell
python scripts\check_android.py
```

会检查：工程结构、`usesCleartextTraffic`、权限、五套密度图标、应用名、
插件是否挂上、web 产物是否同步、本机 JDK。

当前结果：

```
[工程结构]     ✓ build.gradle / wrapper / gradlew.bat
[AndroidManifest] ✓ usesCleartextTraffic=true  ✓ INTERNET  ✓ POST_NOTIFICATIONS
[图标]         ✓ 五套密度 + 自适应图标（蓝底白日历）
[应用名]       ✓ 中南课表
[插件]         ✓ local-notifications（Capacitor） ✓ inappbrowser（Cordova）
[工具链]       ✓ JDK 21
== 结论 == ✓ 工程完整，可以直接 Build
```

## 方式一：Android Studio（最省事）

1. 安装 [Android Studio](https://developer.android.com/studio)（自带 SDK + JDK）
2. `File → Open`，选 **`app/android`** 这个目录（不是 `app`）
3. 等 Gradle Sync 完（第一次会下依赖，几分钟）
4. `Run ▶` 直接装到连着的手机；或 `Build → Build Bundle(s)/APK(s) → Build APK(s)`
5. 产物：`app/android/app/build/outputs/apk/debug/app-debug.apk`

## 方式二：命令行

```powershell
cd app
node node_modules\vite\bin\vite.js build     # 先出 web 产物
node node_modules\@capacitor\cli\bin\capacitor sync android

cd android
.\gradlew.bat assembleDebug
```

需要：

- JDK 17 或 21（本机已有 21）
- Android SDK，设 `ANDROID_HOME`（或用 `local.properties` 写 `sdk.dir=...`）
- 首次构建会下 Gradle 与依赖

## 装到手机

```powershell
adb install -r app\android\app\build\outputs\apk\debug\app-debug.apk
```

没开 USB 调试的话，把 apk 拷进手机点安装也行（要允许"未知来源"）。

## 正式签名（发布用）

```powershell
keytool -genkeypair -v -keystore zn-release.jks -alias zn -keyalg RSA `
  -keysize 2048 -validity 10000
```

在 `app/android/key.properties`（已 gitignore）写：

```properties
storeFile=../../zn-release.jks
storePassword=你的密码
keyAlias=zn
keyPassword=你的密码
```

`app/android/app/build.gradle` 里加 signingConfig（Android Studio 向导也能生成）：

```gradle
def keystoreProperties = new Properties()
def keystoreFile = rootProject.file('key.properties')
if (keystoreFile.exists()) {
    keystoreProperties.load(new FileInputStream(keystoreFile))
}

android {
    signingConfigs {
        release {
            storeFile file(keystoreProperties['storeFile'])
            storePassword keystoreProperties['storePassword']
            keyAlias keystoreProperties['keyAlias']
            keyPassword keystoreProperties['keyPassword']
        }
    }
    buildTypes {
        release {
            signingConfig signingConfigs.release
            minifyEnabled false
        }
    }
}
```

然后：

```powershell
cd app\android; .\gradlew.bat assembleRelease
# 产物：app/build/outputs/apk/release/app-release.apk
```

`.jks` 和 `key.properties` 都已在 `.gitignore` 里，发布包里也不会带（`pack.py` 会排除 `*.keystore/*.jks`）。

## 结构速查

```
app/android/
├─ app/src/main/AndroidManifest.xml     权限 + 明文流量
├─ app/src/main/assets/public/          由 cap sync 从 dist 拷入（不入库）
├─ app/src/main/assets/capacitor.config.json
├─ app/src/main/res/mipmap-*/           图标（scripts/make_android_icons.py 生成）
├─ capacitor-cordova-android-plugins/   InAppBrowser 代码
├─ variables.gradle                     minSdk 26 / target 37
└─ gradlew.bat
```

## 踩坑提醒

| 现象 | 原因 / 处理 |
|---|---|
| 打开 App 白屏 | 没跑 `cap sync`，web 产物没拷进去 |
| 登录页打不开 / 一直转圈 | 缺 `usesCleartextTraffic=true`（教务是 http） |
| 本机模式点了没反应 | 在浏览器里跑，没有 InAppBrowser；只有真机才行 |
| 通知收不到 | Android 13+ 要运行时授权 `POST_NOTIFICATIONS`，首次进设置页会申请 |
| 构建报 `SDK location not found` | 设 `ANDROID_HOME` 或在 `android/local.properties` 写 `sdk.dir` |
| 构建报 JDK 版本 | 用 JDK 17 或 21，别用 8 |

## 图标换新

改 `scripts/make_android_icons.py` 里的配色/形状，然后：

```powershell
python scripts\make_android_icons.py
```

会重写五套密度的 `ic_launcher*.png` 与背景色。
