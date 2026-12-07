# 架构说明

## 与参考项目 zonenan-server 的对应关系

参考项目是 Go + Echo；本项目保持**同样的分层和边界**，实现语言换成 Python + FastAPI。

| zonenan-server (Go/Echo) | 本项目 (Python/FastAPI) | 职责 |
|---|---|---|
| `cmd/` 入口 | `server/`（`python -m server`） | 进程启动、端口、日志 |
| `internal/` 业务包 | `internal/` | 业务实现，外部不直接引用 |
| `internal/config` | `internal/config.py` | 全部配置来自 env（前缀 `ZONENAN_`） |
| `internal/api` 路由 | `internal/api/app.py` | 路由与出入参，只做拼装 |
| Service 层 | `internal/campus/spider.py` | 抓取编排：一次调用 = 一次真实抓取 |
| 校园登录 | `internal/campus/session.py` | CAS 登录、教务接口调用 |
| 设备信任 | `internal/api/security.py` + `devices.py` | 签名 token / 设备凭证 / 撤销 |
| 数据访问 | `internal/store/db.py` | 目前 SQLite，可换 Postgres |
| `deploy/` | `deploy/` | Dockerfile、compose、env 样例 |
| `manage.sh` | `manage.sh` | 运维脚本（start/stop/update/logs） |
| `docs/` | `docs/` | 接口、部署、架构 |

## 目录

```
.
├─ server/                 进程入口（python -m server）
├─ internal/
│  ├─ config.py            配置（env 覆盖）
│  ├─ api/
│  │  ├─ app.py            FastAPI 路由
│  │  ├─ models.py         出入参
│  │  ├─ security.py       HMAC 签名 token / 设备凭证
│  │  └─ devices.py        devices 表：信任与撤销
│  ├─ campus/
│  │  ├─ session.py        CAS 登录 + 教务接口
│  │  ├─ spider.py         抓取编排（同步 + 异步包装）
│  │  ├─ parser.py         课表 HTML / getKbxx 解析
│  │  └─ clock.py          作息时间抓取
│  ├─ calendar/exporter.py JSON / CSV / ICS
│  └─ store/db.py          SQLite 持久化
├─ cli.py                  命令行（probe/login/fetch/export/clock）
├─ tests/test_parser.py    解析与导出自测（不需要网络）
├─ deploy/                 Dockerfile / compose / .env.example
└─ docs/                   接口与部署文档
```

## 数据流

```
App ──POST /auth/campus-login {学号,密码,device_id}──▶ api.app
                                                        │
                                          spider.collect（线程池）
                                                        │
                             ┌──────────────────────────┼───────────────────────┐
                             ▼                          ▼                       ▼
                    session.open_session        session.fetch_kb        clock.get_clock
                    (CAS 登录，复用登录态)      (xskb_list.do)          (学校官网作息)
                                                        │
                                              parser.parse_all / parse_kbxx
                                                        │
                                        store.save_schedule（只存课表与作息）
                             └──────────────────────────┴───────────────────────┘
                                                        │
                             ◀── token + device_credential（密码不落库）
```

## 安全模型（照抄参考项目的思路）

- **不存学校密码**。密码只在一次请求的内存里存在，用来换 storage_state。
- **不存学校 cookie 到客户端**。App 只拿本服务签发的 token。
- **设备凭证**：登录后下发，绑定 学号 + device_id，一年有效；`devices` 表可撤销。
- 撤销设备后 `POST /auth/restore` 立即 403；token 自带 `exp`，密钥 `ZONENAN_SECRET` 一换全失效。
- 受限/未验证状态用 `/auth/me` 的 `campus_verified` 表达。

## 与既定数据彻底断开

| 以前写死的 | 现在从哪来 |
|---|---|
| 学期 `xnm/xqm` | 课表页 `select#xnxq01id` 的 selected 项 |
| 第一周周一 | 课表页「第N周 起始日~结束日」，自动推周一 |
| 作息时间 | 学校官网作息页实时抓（`clock.py`），7 天缓存 |
| 课表 | 每次登录现抓 `xskb_list.do`，再用 `getKbxx.do` 补漏 |
| 考试安排 | 现抓 `POST /jsxsd/xsks/xsksap_list`（期末+期中合并去重） |
