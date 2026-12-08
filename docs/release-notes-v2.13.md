# 中南小助手 v2.13

中南大学课表 App。两种运行模式，同一套界面：

- **本机模式**（手机里默认）：登录、抓取、解析、存储全在手机上完成，没有服务器，数据不出设备
- **服务器模式**：自带 FastAPI 后端，多设备同步、服务端定时抓取、Web Push 上课与出分提醒

## 功能

| 模块 | 内容 |
|---|---|
| 课表 | 周次切换、课程色块、详情弹层、实践课备注、当前周自动定位 |
| 今日 | 今天几节、下一节是哪门 |
| 考试 | 期末考试列表：日期、时段、考场、座位号、倒计时 |
| 成绩 | 加权平均、总学分、不及格数、**6 种 GPA 算法**、等级考试成绩 |
| 提醒 | 上课前 N 分钟本地通知（本机模式）/ Web Push（服务器模式）、出分提醒 |
| 小组件 | 今日课表、本周课表桌面小组件 |
| 其它 | 专注计时、导出 .ics、诊断信息 |

## 安装包

| 项 | 值 |
|---|---|
| 文件名 | `zn-csu-debug.apk` |
| 版本 | 2.13（versionCode 24） |
| 大小 | 6.11 MB |
| 包名 | `com.example.zonenan` |
| 最低系统 | Android 8.0（API 26） |
| 签名 | debug（V2），可直接侧载 |
| 权限 | INTERNET、POST_NOTIFICATIONS、SCHEDULE_EXACT_ALARM、RECEIVE_BOOT_COMPLETED、WAKE_LOCK |

安装：下载 APK 后允许「未知来源」直接装。

首次使用：打开 App →「在本机登录」→ 在弹出的教务系统页面登录一次 → 回来自动显示课表。

## 数据与隐私

- 课表、成绩、考试只存手机本地（localStorage / 应用沙盒）；退出登录即清空
- 唯一的对外访问是中南大学教务系统与统一身份认证
- 仓库与安装包不含任何个人数据、登录态或密钥
- `python scripts/check_local.py` 可复核：没有第三方统计/监控 SDK

## 从源码构建

```powershell
python scripts/check_android.py
python scripts/fetch_gradle.py            # 网络差时：分块续传下 Gradle
$env:GRADLE_ZIP="C:\Android\gradle-9.8.2-bin.zip"
powershell -ExecutionPolicy Bypass -File scripts\build_apk.ps1
```

更多见 `docs/app-build.md`、`docs/phone-only.md`。
