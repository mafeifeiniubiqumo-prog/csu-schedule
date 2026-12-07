# -*- coding: utf-8 -*-
"""集中配置：全部可用环境变量覆盖（前缀 ZONENAN_）

效仿 zonenan-server 的做法：配置只从环境读，代码里不写生产值。
本地不设环境变量时，用下面这些默认值即可直接跑。
"""
import os
from pathlib import Path

# ---------------------------------------------------------------- 路径
ROOT = Path(__file__).resolve().parent.parent          # 仓库根
DATA = Path(os.getenv("ZONENAN_DATA_DIR", ROOT / "data"))
DATA.mkdir(parents=True, exist_ok=True)

DB_PATH = Path(os.getenv("ZONENAN_DB_PATH", DATA / "app.db"))

# ---------------------------------------------------------------- 教务系统
HOME = os.getenv("ZONENAN_CAMPUS_HOME", "http://csujwc.its.csu.edu.cn")
SSO = f"{HOME}/sso.jsp"
XSMAIN = f"{HOME}/jsxsd/framework/xsMain.jsp"

# 强智课表接口候选（第一个返回 kbcontent 的生效）
KB_PATHS = [
    "/jsxsd/xskb/xskb_list.do",
    "/xskb/xskb_list.do",
    "/jsxsd/xskb/xskb_cxXsKb.do",
]
# 中南教务的类 JSON 课表接口（补充源，字段不全但结构稳）
KBXX_PATH = "/jsxsd/kbxx/getKbxx.do"

# 我的考试（考试安排查询）——表单提交到 xsksap_list
EXAM_QUERY_PATH = "/jsxsd/xsks/xsksap_query?Ves632DSdyV=NEW_XSD_KSBM"
EXAM_LIST_PATH = "/jsxsd/xsks/xsksap_list"
EXAM_STAGE_LABELS = {"1": "期初", "2": "期中", "3": "期末"}
# 抓哪些阶段（默认期中和期末，考完的期初没意义）
EXAM_STAGES = ["3", "2"]

# 我的成绩：表单 Form1 POST 到 cjcx_list，xnxq01id 为空=全部学期
GRADE_QUERY_PATH = "/jsxsd/kscj/cjcx_list?Ves632DSdyV=NEW_XSD_WDCJ"
GRADE_LIST_PATH = "/jsxsd/kscj/cjcx_list"
# 等级考试成绩（四六级、计算机等级等）
LEVEL_PATH = "/jsxsd/kscj/djkscj_list"

# 作息时间来源（学校官网），按顺序尝试
CLOCK_SOURCES = [
    "https://www.csu.edu.cn/info/1050/1215.htm",
    "http://www.csu.edu.cn/info/1050/1215.htm",
]
CLOCK_TTL_DAYS = int(os.getenv("ZONENAN_CLOCK_TTL_DAYS", "7"))

UA = os.getenv(
    "ZONENAN_UA",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
)

# ---------------------------------------------------------------- 登录页
USER_SELS = [
    "input[name='username']", "#username", "input[name='uname']",
    "input[placeholder*='学号']", "input[placeholder*='账号']",
    "input[placeholder*='用户名']",
]
PWD_SELS = [
    "input[name='password']", "#password", "input[placeholder*='密码']",
]
BTN_SELS = [
    "#login_submit", "button[type='submit']", "button:has-text('登录')",
    ".login-btn", "a:has-text('登录')", "[class*=login][class*=btn]",
]
TAB_TEXTS = ["账号密码登录", "密码登录", "账号登录", "用户名登录", "密码登陆"]
ERR_WORDS = ["密码错误", "用户名或密码", "账号不存在", "账号已锁定", "认证失败"]

# ---------------------------------------------------------------- 学期
XQM_MAP = {"1": "3", "2": "12", "3": "16"}   # 强智 xqm
DEFAULT_XNM = "2026"

# ---------------------------------------------------------------- 安全
TOKEN_TTL_DAYS = int(os.getenv("ZONENAN_TOKEN_TTL_DAYS", "30"))
DEVICE_CREDENTIAL_TTL_DAYS = int(
    os.getenv("ZONENAN_DEVICE_CREDENTIAL_TTL_DAYS", "365"))
# 签名密钥：生产必须设置，否则重启后所有 token 失效
SECRET = os.getenv("ZONENAN_SECRET", "change-me-in-production")

# ---------------------------------------------------------------- 离线模式
# ZONENAN_OFFLINE=1 时：不访问任何校外地址（作息时间只用缓存/内置值），
# 也不真正发送 Web Push（那必然要经过浏览器的推送通道）。
OFFLINE = os.getenv("ZONENAN_OFFLINE", "0") == "1"

# ---------------------------------------------------------------- 成绩 / GPA
# 默认 GPA 算法（见 internal/gpa.py：standard4 / pku4 / pku_formula / wes4 / uoft4 / linear5）
GPA_MODEL = os.getenv("ZONENAN_GPA_MODEL", "standard4")

# ---------------------------------------------------------------- 展示
WEEKDAY_CN = ["周一", "周二", "周三", "周四", "周五", "周六", "周日"]
DEFAULT_WEEKS = 20


def state_path(uid: str) -> Path:
    """每个用户一份 Playwright storage_state（强智单浏览器单账号）"""
    return DATA / f"state_{uid}.json"
