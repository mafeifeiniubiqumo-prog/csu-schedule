# 部署

## 本机直接跑（开发）

```powershell
cd C:\ai-works\csu-schedule
python -m pip install -r requirements.txt
python -m playwright install chromium
$env:ZONENAN_SECRET="随便一长串随机字符"
python -m server           # 默认 127.0.0.1:8000
```

## Docker（生产推荐）

```bash
cp deploy/.env.example deploy/.env
# 改掉 ZONENAN_SECRET
bash manage.sh start
bash manage.sh status
bash manage.sh logs
curl http://127.0.0.1:8000/health
```

镜像里已执行 `playwright install --with-deps chromium`，容器内直接能跑登录。

## 环境变量

| 变量 | 默认 | 说明 |
|---|---|---|
| `ZONENAN_SECRET` | `change-me-in-production` | 签名密钥，**生产必改** |
| `ZONENAN_HOST` | `127.0.0.1` | 监听地址，容器内用 `0.0.0.0` |
| `ZONENAN_PORT` | `8000` | 端口 |
| `ZONENAN_DATA_DIR` | `<repo>/data` | 登录态、原始 HTML、导出物 |
| `ZONENAN_DB_PATH` | `<DATA>/app.db` | SQLite 路径 |
| `ZONENAN_CAMPUS_HOME` | 中南教务地址 | 换学校改这里 |
| `ZONENAN_TOKEN_TTL_DAYS` | `30` | 访问 token 有效期 |
| `ZONENAN_DEVICE_CREDENTIAL_TTL_DAYS` | `365` | 设备凭证有效期 |
| `ZONENAN_CLOCK_TTL_DAYS` | `7` | 作息缓存天数 |

## 反向代理（nginx）

```nginx
location / {
    proxy_pass http://127.0.0.1:8000;
    proxy_set_header Host $host;
    proxy_set_header X-Real-IP $remote_addr;
    proxy_read_timeout 120s;      # 登录要跑浏览器，别设太短
}
```

## 运维要点

- **登录态会过期**：强智 session 几十分钟无操作即失效。`/schedule/refresh` 报 400 时让 App 重新登录。
- **并发**：每个用户一个独立的浏览器上下文，不要共用 `state_<uid>.json`。
- **磁盘**：`data/` 会存原始 HTML 与 .ics，定期清理即可，删了不影响数据库。
- **改密钥**：换 `ZONENAN_SECRET` 后所有旧 token 与设备凭证立即失效，用户需重新登录。
