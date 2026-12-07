# 打包与个人数据隔离

## 一句规则

**仓库和发布包里都不出现：登录态、数据库、课表文件、密钥、截图。**

这些都放在 `data/`、`docs/screenshots/`、`deploy/.env`、`*.pem` 里，三层同时拦住：

| 层 | 文件 | 作用 |
|---|---|---|
| git | `.gitignore` | 不进版本库 |
| docker | `.dockerignore` | 不进镜像构建上下文 |
| 发布包 | `scripts/pack.py` | 不进 zip，且打包后自动校验 |

## 会被排除的内容

```
data/                    state_<学号>.json（含教务 Cookie）、app.db、
                         schedule.json / .csv / .ics、kb_<学期>.html、vapid_private.pem
docs/screenshots/         本地截图（画面里就是真实课表）
deploy/.env               生产密钥
app/node_modules/  app/dist/
tests/_out/               测试产物
**/__pycache__  *.pyc  *.db  *.pem  *.log
```

## 打发布包

```powershell
python scripts\pack.py
```

输出：`release/zonenan-csu-<时间>.zip`，并立刻做一次校验：

```
== 打包校验：zonenan-csu-20261203-0030.zip ==
  文件数: 58
  包大小: 210.4 KB
  敏感标记: state_, vapid_private, <你的学号>, <你的密码>
  ✓ 通过：没有个人数据、登录态、密钥、截图
```

校验做两件事：

1. **按路径查**：`data/`、`state_*`、`*.db`、`*.pem`、`deploy/.env`、`screenshots/`、`node_modules/` 一出现就判不合格。
2. **按内容查**：所有文本文件里搜敏感标记。

敏感标记从哪来？三个地方（打包脚本本身不含任何个人信息）：

| 来源 | 用法 |
|---|---|
| 内置 | `state_`、`vapid_private` 这类结构性标记 |
| 本地 `.pack-secrets` | 一行一个学号/手机号/密码，**已被 gitignore** |
| 环境变量 `PACK_SECRETS` | `PACK_SECRETS="学号,密码"` |

临时追加：

```powershell
python scripts\pack.py --forbid 我的手机号
```

只检查已有的包：

```powershell
python scripts\pack.py --verify-only
```

## 部署到服务器后

`data/` 目录是运行时才生成的，里面会有：

- `state_<学号>.json`：教务登录态（相当于 Cookie，务必不要外传）
- `app.db`：订阅、设备信任、课表缓存
- `vapid_private.pem`：推送私钥（丢了要重新订阅）

建议权限收紧：

```bash
chmod 700 data
chmod 600 data/vapid_private.pem data/app.db data/state_*.json
```

## 客户端那边的口径

- 密码只在首次登录那一次请求里出现，服务端不存、日志不打。
- App 本地只存 `token` 和 `device_credential`，不存密码。
- 退出登录会清掉这两样；想连服务端记录一起清，就调 `/push/unsubscribe` 后删 `data/app.db` 里对应行。
