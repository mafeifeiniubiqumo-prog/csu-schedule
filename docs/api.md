# API

Base URL：`http://127.0.0.1:8000`（生产换域名）

鉴权：`Authorization: Bearer <token>`，也支持 `?token=`。

## 登录

### POST /auth/campus-login

```json
{
  "username": "20230001",
  "password": "******",
  "device_id": "android-8f3c1d2a",
  "xnm": null,
  "xqm": null,
  "refresh_clock": false
}
```

响应：

```json
{
  "token": "...",
  "device_credential": "...",
  "uid": "20230001",
  "semester": "2026-2027-1",
  "first_monday": "20260907",
  "count": 22,
  "remarks": 3,
  "clock_origin": "live",
  "sources": {"kb_html": "/jsxsd/xskb/xskb_list.do",
              "kbxx": "/jsxsd/kbxx/getKbxx.do", "kbxx_added": 0}
}
```

`password` 只在这次请求里用，服务端不保存。`device_credential` 请存进客户端安全存储，
下次可用 `/auth/restore` 免密码换 token。

### POST /auth/restore

```json
{"device_credential": "...", "device_id": "android-8f3c1d2a"}
```

→ `{"token": "...", "uid": "..."}`；设备被撤销返回 403。

### GET /auth/me

→ `{"uid","campus_verified","semester","first_monday","updated_at","count"}`

## 课表

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/schedule?week=3` | 某一周：`courses`、`clock`（节次→起止时间）、`weeks`、`remarks` |
| GET | `/schedule/all` | 全学期 + 课表元数据 |
| POST | `/schedule/refresh?xnm=&xqm=` | 重新抓（复用登录态，不用密码） |
| GET | `/schedule/ics` | 下载 .ics，含时区 `Asia/Shanghai` |

`courses` 每条：

```json
{"name":"高等数学D","teacher":"运东方[助理研究员]","room":"C座304",
 "day":3,"sec":"01-02","weeks":"9-16(周)","weeks_list":[9,10,11,12,13,14,15,16]}
```

`day`：1=周一 … 7=周日。`sec`：`01-02` 这种大节编号。

`clock`：

```json
{"01-02":["08:00","09:40"],"03-04":["10:00","11:40"],
 "05-06":["14:00","15:40"],"07-08":["16:00","17:40"],"09-10":["19:00","20:40"]}
```

## 作息

`GET /clock` → `{origin, source, fetched_at, sections, blocks}`
`GET /clock?force=true` → 强制重新抓

`origin`：`live`（刚抓的）/ `cache`（缓存未过期）/ `seed`（网络不通的兜底）。

## 成绩

`GET /grades` —— 全部学期的有效成绩，按获得学期倒序。

```json
{
  "count": 5,
  "summary": {
    "count": 5, "credits": 14.0, "average": 85.43, "failed": 0,
    "default_model": "standard4",
    "gpa": {"standard4": 3.07, "pku4": 3.47, "pku_formula": 3.5,
            "wes4": 3.64, "uoft4": 3.64, "linear5": 3.54},
    "models": [{"key": "standard4", "name": "标准 4.0（中南）", "scale": 4.0}]
  },
  "grades": [
    {"seq": "1", "first_term": "2026-2027-1", "term": "2026-2027-1",
     "name": "军事理论", "score": "92", "score_num": 92, "credit": "2.0",
     "credit_num": 2.0, "attr": "必修", "nature": "理论课", "way": "正常",
     "gp": {"standard4": 4.0, "pku4": 4.0, "pku_formula": 3.81,
            "wes4": 4.0, "uoft4": 4.0, "linear5": 4.2}}
  ]
}
```

说明：

- 来源 `POST /jsxsd/kscj/cjcx_list`（表单 `xnxq01id` 为空=全部学期）。
- `score` 保留原文（`92` 或 `优秀`），`score_num` 是百分制数值：
  优/优秀=95，良/良好=85，中/中等=75，差=65，及格/合格=60，不及格/不合格=0，缓考=不计入。
  这套等级映射照 [izhx/CSU-GPA](https://github.com/izhx/CSU-GPA)。
- `summary.average` 是按学分加权的平均分；`failed` 是百分制 <60 的门数。
- `gp` 是每门课在 6 个模型下的绩点，前端切模型不用重算。
- 模型清单见 [internal/gpa.py](../internal/gpa.py)，算法来源都是 MIT 项目。

## 期末考试

`GET /exams`

```json
{
  "semester": "2026-2027-1",
  "count": 1,
  "updated_at": "2026-12-03T00:41:12",
  "exams": [
    {
      "no": "1", "stage": "期末", "session": "大学计算机基础06",
      "code": "950601T10", "name": "大学计算机基础",
      "time_text": "2027-01-17 10:00~11:30",
      "date": "2027-01-17", "start": "10:00", "end": "11:30",
      "start_at": "2027-01-17 10:00",
      "room": "潇湘校区新校区综合实验楼机房415",
      "seat": "46", "note": ""
    }
  ]
}
```

数据来源：`POST /jsxsd/xsks/xsksap_list`（表单 `xnxqid` + `xqlb`，3=期末 2=期中）。
每次登录/刷新都会重新抓，默认同时查期末和期中再合并去重、按考试时间升序。

## 等级考试成绩

`GET /level-exams`

```json
{
  "count": 2,
  "level_exams": [
    {"no": "1", "name": "英语四级", "score_written": "480", "score_machine": "",
     "score_total": "480", "level_written": "B", "level_machine": "",
     "level_total": "B", "date": "2026-12-12"}
  ]
}
```

来源 `GET /jsxsd/kscj/djkscj_list`。这张表是**两级表头**：

```
序号 | 考级课程(等级) | 分数类成绩(colspan=3)      | 等级类成绩(colspan=3)      | 考级时间
     |              | 笔试 | 机试 | 总成绩     | 笔试 | 机试 | 总成绩     |
```

数据从第 3 行开始，按 9 列布局取；列数不对会退化成宽松解析（只取课程名 + 总成绩 + 时间）。

## 上课推送

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/push/public-key` | 订阅用 VAPID 公钥（applicationServerKey） |
| POST | `/push/subscribe` | `{subscription, advance, grade_alerts}` |
| POST | `/push/grade-alerts?enabled=true` | 单独开关出分提醒 |
| POST | `/push/unsubscribe` | `{endpoint}` |
| GET | `/push/status` | 订阅数、提前时间、出分提醒是否开 |
| POST | `/push/test` | 立刻给本账号所有订阅发一条测试通知 |

服务端 `lifespan` 里常驻调度器，默认 30 秒一轮（`ZONENAN_PUSH_TICK_SECONDS`）：

1. 读每个账号缓存下来的课表与作息；
2. 判断本周是否有课（`weeks_list`）；
3. 算出某天某节的上课时刻，提前 N 分钟落进窗口就推；
4. 写 `push_log` 去重，重启也不会重复推；
5. 推送返回 404/410 时自动删除失效订阅。

**出分提醒**是另一个循环（`ZONENAN_SCAN_MINUTES`，默认 60 分钟）：

1. 找出所有开了出分提醒、且有有效订阅的学号；
2. 用已保存的教务登录态重抓一次成绩和等级考试（**不需要密码**）；
3. 和 `grade_seen` 表里的快照比对：
   - 没见过 → 推「出分了：课程名」
   - 分数变了 → 推「成绩更新：课程名，78 → 92」
4. 更新快照并刷新课表缓存。

## 其它

`GET /health` → `{"ok": true, "campus": "http://csujwc.its.csu.edu.cn"}`

## curl 示例

```bash
TOKEN=$(curl -s -X POST http://127.0.0.1:8000/auth/campus-login \
  -H 'Content-Type: application/json' \
  -d '{"username":"学号","password":"密码","device_id":"pc-1"}' | jq -r .token)

curl -s "http://127.0.0.1:8000/schedule?week=3" -H "Authorization: Bearer $TOKEN" | jq
curl -s "http://127.0.0.1:8000/schedule/ics" -H "Authorization: Bearer $TOKEN" -o schedule.ics
```
