# -*- coding: utf-8 -*-
"""强智 jsxsd 课表 HTML 解析（按中南真实结构写）

真实单元格结构（已实测）：

    <td>
      <div id="HASH-3-1" class="kbcontent1">课程名<br/><font title='周次(节次)'>2-4,8(周)</font>
                                          <br/><font title='教室'>A座124</font><br/>----...</div>
      <div id="HASH-3-2" style="display:none" class="kbcontent">课程名<br/>
          <font title='老师'>冯杰[副教授],...</font><br/>
          <font title='周次(节次)'>2-4,8(周)</font><br/>
          <font title='教室'>A座124</font><br/>---------------------...</div>
      <input type="hidden" name="jx0415zbdiv_1" value="HASH-3-1">
    </td>

要点：
  * 必须读隐藏的 ``div.kbcontent``，它才有 ``老师``；``kbcontent1`` 是精简版没有教师。
  * div id 后缀 ``-{星期}-{序号}``，星期 1=周一 … 7=周日，比按列推断可靠。
  * 节次来自同一行左侧 ``<th>1－2</th>``（全角减号）。
  * 课程之间用 5 个以上的短横线分隔。
  * 最后一行 ``备注:`` + ``td colspan=7`` 是实践课（军训等），单独收进 remarks。
"""
import json
import re
from html import unescape as html_unescape

from lxml import html as LH

WEEKDAY_NAMES = ["星期日", "星期一", "星期二", "星期三",
                 "星期四", "星期五", "星期六"]
DASH_RE = re.compile(r"-{5,}")
FONT_TPL = r"<font[^>]*title\s*=\s*['\"]%s['\"][^>]*>(.*?)</font>"
SEC_RE = re.compile(r"(\d{1,2})\s*[－—\-~]\s*(\d{1,2})")
DAY_RE = re.compile(r"-(\d+)-(\d+)\s*$")


# ----------------------------------------------------------------- 文本工具
def clean(text):
    return re.sub(r"[ \t\u00a0]+", " ", (text or "").replace("\r", "")).strip()


def strip_tags(fragment):
    return clean(html_unescape(re.sub(r"<[^>]+>", "", fragment or "")))


def _font(block, title):
    m = re.search(FONT_TPL % re.escape(title), block or "", re.S)
    return strip_tags(m.group(1)) if m else ""


# ----------------------------------------------------------------- 单元格
def normalize_sec(text):
    m = SEC_RE.search(clean(text))
    return "%02d-%02d" % (int(m.group(1)), int(m.group(2))) if m else ""


def sec_from_weeks(weeks):
    """'1-16周(3-4节)' 这种情况，周次串里还带着节次"""
    m = re.search(r"[（(]\s*(\d{1,2})\s*[－—\-~]\s*(\d{1,2})\s*节", weeks or "")
    return "%02d-%02d" % (int(m.group(1)), int(m.group(2))) if m else ""


def parse_block(block_html):
    """一个课程块 -> dict 或 None"""
    if not block_html or not block_html.strip():
        return None
    # 分隔线后面常常紧跟一个 <br>，先把开头的换行标签清掉，否则课程名会变空
    block_html = re.sub(r"^\s*(?:<br\s*/?>\s*)+", "", block_html)
    block_html = re.sub(r"(?:\s*<br\s*/?>)+\s*$", "", block_html)
    if not block_html.strip():
        return None

    teacher = _font(block_html, "老师")
    weeks = _font(block_html, "周次(节次)")
    room = _font(block_html, "教室")

    head = re.split(r"<br", block_html, maxsplit=1)[0]
    name = strip_tags(head)

    # 老版本 / 其他学校：没有 font 标记，退回纯文本行推断
    if not (weeks or room):
        lines = [strip_tags(x) for x in re.split(r"<br\s*/?>", block_html)]
        lines = [x for x in lines if x and not DASH_RE.fullmatch(x)]
        if not lines:
            return None
        name = name or lines[0]
        for line in lines[1:]:
            if line == name:
                continue
            if not weeks and "周" in line:
                weeks = line
            elif not room and re.search(r"楼|室|座|场|馆|[A-Za-z]?\d{2,4}", line):
                room = line
            elif not teacher and "周" not in line:
                teacher = line

    name = clean(name)
    if not name or name in ("&nbsp;", "　"):
        return None
    return {"name": name, "teacher": teacher, "weeks": weeks, "room": room}


def parse_cell_div(div):
    """一个 kbcontent div -> 若干课程块"""
    raw = LH.tostring(div, encoding="unicode")
    inner = re.sub(r"^\s*<div[^>]*>", "", raw)
    inner = re.sub(r"</div>\s*$", "", inner)
    out = []
    for block in DASH_RE.split(inner):
        course = parse_block(block)
        if course:
            out.append(course)
    return out


# ----------------------------------------------------------------- 周次
def expand_weeks(spec, default=None):
    """'1-16周(单)' / '2-4,8-12(周)' / '2-4,8-20(双周)' -> [..]"""
    spec = (spec or "").strip()
    if not spec:
        return list(range(1, int(default or 20) + 1))
    odd = "单" in spec
    even = "双" in spec
    body = re.sub(r"[（）()单双周\s]", "", spec)
    weeks = set()
    for part in re.split(r"[,，、;；/]", body):
        if not part:
            continue
        m = re.match(r"^(\d+)\s*[-~]\s*(\d+)$", part)
        if m:
            a, b = int(m.group(1)), int(m.group(2))
            if a <= b:
                weeks |= set(range(a, b + 1))
        elif part.isdigit():
            weeks.add(int(part))
    if odd:
        weeks = {w for w in weeks if w % 2 == 1}
    if even:
        weeks = {w for w in weeks if w % 2 == 0}
    return sorted(weeks)


# ----------------------------------------------------------------- 备注
def parse_remarks_cell(td):
    """备注行：'军事技能 孙振宇 5-8周;' 每行一门实践课"""
    text = LH.tostring(td, encoding="unicode")
    text = re.sub(r"(?i)<br\s*/?>", "\n", text)
    text = strip_tags_keep_lines(text)
    out = []
    for line in text.split("\n"):
        line = clean(line).rstrip(";；")
        if not line or "点击查看" in line or "备注" in line:
            continue
        m = re.match(r"^(\S+?)\s+(\S+?)\s+(\d.*周.*)$", line)
        if m:
            out.append({"name": m.group(1), "teacher": m.group(2),
                        "weeks": m.group(3), "room": ""})
        else:
            out.append({"name": line, "teacher": "", "weeks": "", "room": ""})
    return out


def strip_tags_keep_lines(fragment):
    return html_unescape(re.sub(r"<[^>]+>", "", fragment or ""))


# ----------------------------------------------------------------- 主入口
def _kbtables(doc):
    tables = doc.xpath("//table[@id='kbtable']")
    good = [t for t in tables if t.xpath(".//div[contains(@class,'kbcontent')]")]
    if good:
        return good[:1]
    tables = doc.xpath("//table[contains(@class,'Nsb')]")
    good = [t for t in tables if t.xpath(".//div[contains(@class,'kbcontent')]")]
    return good[:1] or tables[:1]


def _pick_div(td):
    """优先取隐藏的 kbcontent（含教师），退回 kbcontent1"""
    divs = td.xpath("./div")
    for cls_name in ("kbcontent", "kbcontent1"):
        for div in divs:
            if (div.get("class") or "").strip() == cls_name:
                if div.text_content().strip() not in ("", "\xa0"):
                    return div
    for div in divs:
        if "kbcontent" in (div.get("class") or ""):
            if div.text_content().strip() not in ("", "\xa0"):
                return div
    return None


def day_from_id(div):
    m = DAY_RE.search(div.get("id") or "")
    return int(m.group(1)) if m else 0


def day_from_columns(table):
    """兜底：按表头列位置推断 div 属于星期几"""
    trs = table.xpath("./tr | ./tbody/tr")
    if not trs:
        return {}
    mapping = {}
    for c, cell in enumerate(trs[0].xpath("./th | ./td")):
        text = clean(cell.text_content())
        for idx, name in enumerate(WEEKDAY_NAMES):
            if name and name in text:
                mapping[c] = idx if idx else 7
    return mapping


def dedupe(items, keys=("name", "day", "sec", "weeks", "room")):
    seen, out = set(), []
    for item in items:
        key = tuple(item.get(k) for k in keys)
        if key in seen:
            continue
        seen.add(key)
        out.append(item)
    return out


def parse_all(body, default_weeks=None):
    """课表 HTML -> {'courses': [...], 'remarks': [...]}"""
    result = {"courses": [], "remarks": []}
    if not body:
        return result
    try:
        doc = LH.fromstring(body)
    except Exception:
        return result

    for table in _kbtables(doc):
        col2day = day_from_columns(table)
        last_sec = ""
        for tr in table.xpath("./tr | ./tbody/tr"):
            for th in tr.xpath("./th"):
                sec = normalize_sec(th.text_content())
                if sec:
                    last_sec = sec
            for c, td in enumerate(tr.xpath("./td")):
                if int(td.get("colspan") or 1) > 1:
                    result["remarks"].extend(parse_remarks_cell(td))
                    continue
                div = _pick_div(td)
                if div is None:
                    continue
                day = day_from_id(div) or col2day.get(c + 1) or col2day.get(c) or 0
                for course in parse_cell_div(div):
                    course["day"] = day
                    course["sec"] = sec_from_weeks(course["weeks"]) or last_sec
                    course["weeks_list"] = expand_weeks(course["weeks"], default_weeks)
                    result["courses"].append(course)

    result["courses"] = dedupe(result["courses"])
    result["remarks"] = dedupe(result["remarks"],
                               keys=("name", "teacher", "weeks"))
    return result


def parse_kb(body, default_weeks=None):
    """只要课程列表（保持兼容）"""
    return parse_all(body, default_weeks)["courses"]


def week_view(courses, week):
    return [c for c in courses if week in c.get("weeks_list", [])]


def semester_weeks(courses):
    weeks = set()
    for c in courses:
        weeks.update(c.get("weeks_list", []))
    return sorted(weeks)


# ----------------------------------------------------------------- 考试
EXAM_TIME_RE = re.compile(
    r"(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})"
    r"(?:\s+(\d{1,2}):(\d{2})\s*[~～\-—]\s*(\d{1,2}):(\d{2}))?")


def parse_exam_time(text):
    """'2027-01-17 10:00~11:30' -> (date, start, end, start_dt_text)"""
    m = EXAM_TIME_RE.search(clean(text) or "")
    if not m:
        return "", "", "", ""
    y, mo, d = int(m.group(1)), int(m.group(2)), int(m.group(3))
    date_str = f"{y:04d}-{mo:02d}-{d:02d}"
    if m.group(4) is None:
        return date_str, "", "", date_str
    start = f"{int(m.group(4)):02d}:{m.group(5)}"
    end = f"{int(m.group(6)):02d}:{m.group(7)}"
    return date_str, start, end, f"{date_str} {start}"


def parse_exams(body):
    """考试安排页 -> 考试列表

    表格 id=dataList，表头如：
    序号 | 考试阶段 | 考试场次 | 课程编号 | 课程名称 | 考试时间 |
    考场 | 座位号 | 准考证号 | 备注说明 | 操作
    """
    if not body:
        return []
    try:
        doc = LH.fromstring(body)
    except Exception:
        return []

    tables = doc.xpath("//table[@id='dataList']") or doc.xpath("//table")
    exams = []
    for table in tables:
        rows = table.xpath("./tr | ./tbody/tr")
        if not rows:
            continue
        header = [clean(c.text_content()) for c in rows[0].xpath("./td | ./th")]
        if not any("课程名称" in h for h in header):
            continue
        col = {name: i for i, name in enumerate(header)}

        def cell(cells, name):
            i = col.get(name)
            return cells[i] if i is not None and i < len(cells) else ""

        for tr in rows[1:]:
            cells = [clean(c.text_content()) for c in tr.xpath("./td")]
            if len(cells) < len(header) or not any(cells):
                continue
            name = cell(cells, "课程名称")
            if not name:
                continue
            date_str, start, end, start_text = parse_exam_time(cell(cells, "考试时间"))
            exams.append({
                "no": cell(cells, "序号"),
                "stage": cell(cells, "考试阶段"),
                "session": cell(cells, "考试场次"),
                "code": cell(cells, "课程编号"),
                "name": name,
                "time_text": cell(cells, "考试时间"),
                "date": date_str,
                "start": start,
                "end": end,
                "start_at": start_text,
                "room": cell(cells, "考场"),
                "seat": cell(cells, "座位号"),
                "note": cell(cells, "备注说明"),
            })
    return dedupe(exams, keys=("name", "date", "start", "stage", "room"))


# ----------------------------------------------------------------- getKbxx.do
KBXX_KV_RE = re.compile(r"^\s*([^：:]+)[：:]\s*(.*)$")


def parse_kbxx(text, default_weeks=None):
    """解析 /jsxsd/kbxx/getKbxx.do 返回的“类 JSON”

    每条形如::

        {"jc":2,"xq":2,"kcmc":"现代汉语（一）",
         "title":"课程名称：现代汉语（一）\\n上课教师：陶瑷丽[副教授]\\n
                  周次：2-4,9-15(周)\\n星期：星期一\\n节次：0304节\\n上课地点：B座217\\n"}

    ``xq`` 是星期+1（周一=2、周日=1），``jc`` 是第几个大节（1=01-02）。
    缺点：同一门课在不同周次/教室的多个安排只会返回其中一条，
    所以只作为 HTML 之外的补充源。
    """
    if not text:
        return []
    text = text.strip()
    if not text.startswith("["):
        return []
    try:
        items = json.loads(text)
    except Exception:
        # 末尾常有脏字符，宽松修一下
        fixed = re.sub(r",\s*]", "]", text)
        try:
            items = json.loads(fixed)
        except Exception:
            return []

    courses = []
    for item in items:
        title = item.get("title") or ""
        kv = {}
        for line in title.split("\n"):
            m = KBXX_KV_RE.match(line)
            if m:
                kv[m.group(1).strip()] = m.group(2).strip()
        name = kv.get("课程名称") or ""
        if not name:
            continue                      # 备注行（实践课）没有课程名，丢掉
        jc = int(item.get("jc") or 0)
        xq = int(item.get("xq") or 0)
        day = xq - 1                      # getKbxx 的 xq = 星期 + 1
        if not (1 <= jc <= 6) or not (1 <= day <= 7):
            continue
        sec = "%02d-%02d" % (jc * 2 - 1, jc * 2)
        course = {
            "name": clean(name),
            "teacher": kv.get("上课教师", ""),
            "weeks": kv.get("周次", ""),
            "room": kv.get("上课地点", ""),
            "day": day,
            "sec": sec,
        }
        course["weeks_list"] = expand_weeks(course["weeks"], default_weeks)
        courses.append(course)
    return dedupe(courses)


def merge_courses(primary, extra):
    """以 primary 为主，extra 只补 primary 没有的（按 课程+星期+节次+周次 判重）"""
    have = {(c.get("name"), c.get("day"), c.get("sec"), c.get("weeks"))
            for c in primary}
    added = 0
    for c in extra:
        key = (c.get("name"), c.get("day"), c.get("sec"), c.get("weeks"))
        if key in have:
            continue
        primary.append(c)
        have.add(key)
        added += 1
    return primary, added


# ----------------------------------------------------------------- 成绩
def grade_score_num(text):
    """成绩文本 -> 百分制数值（等级映射见 internal/gpa.py，与 CSU-GPA 一致）"""
    from internal import gpa
    return gpa.score_of(text)


def parse_grades(body):
    """有效成绩查询页 -> 成绩列表

    table#dataList 表头：
    (空) | 序号 | 初修学期 | 获得学期 | 课程 | 成绩 | 学分 | 课程属性 | 课程性质 | 获得方式
    """
    if not body:
        return []
    try:
        doc = LH.fromstring(body)
    except Exception:
        return []

    tables = doc.xpath("//table[@id='dataList']") or doc.xpath("//table")
    grades = []
    for table in tables:
        rows = table.xpath("./tr | ./tbody/tr")
        if not rows:
            continue
        header = [clean(c.text_content()) for c in rows[0].xpath("./td | ./th")]
        if "课程" not in header or "成绩" not in header:
            continue
        col = {name: i for i, name in enumerate(header) if name}

        def cell(cells, name):
            i = col.get(name)
            return cells[i] if i is not None and i < len(cells) else ""

        for tr in rows[1:]:
            cells = [clean(c.text_content()) for c in tr.xpath("./td | ./th")]
            if len(cells) < len(header) or not any(cells):
                continue
            name = cell(cells, "课程")
            if not name or name == "课程":
                continue
            score_text = cell(cells, "成绩")
            credit_text = cell(cells, "学分")
            grades.append({
                "seq": cell(cells, "序号"),
                "first_term": cell(cells, "初修学期"),
                "term": cell(cells, "获得学期"),
                "name": name,
                "score": score_text,
                "score_num": grade_score_num(score_text),
                "credit": credit_text,
                "credit_num": grade_score_num(credit_text) or 0.0,
                "attr": cell(cells, "课程属性"),
                "nature": cell(cells, "课程性质"),
                "way": cell(cells, "获得方式"),
            })
    return dedupe(grades, keys=("name", "term", "score"))


def grade_summary(grades):
    """统计 + 各模型 GPA（实现见 internal/gpa.py）"""
    from internal import gpa
    return gpa.summary(grades)


# ----------------------------------------------------------------- 等级考试
def parse_level_exams(body):
    """等级考试成绩（四六级、计算机等级…）

    中南的表是两级表头：

        序号 | 考级课程(等级) | 分数类成绩(colspan=3) | 等级类成绩(colspan=3) | 考级时间
             |              | 笔试 | 机试 | 总成绩  | 笔试 | 机试 | 总成绩  |

    数据从第 3 行开始；按 9 列布局取，列数不对就退化成宽松解析。
    """
    if not body:
        return []
    try:
        doc = LH.fromstring(body)
    except Exception:
        return []

    rows_out = []
    for table in doc.xpath("//table[@id='dataList']") or doc.xpath("//table"):
        rows = table.xpath("./tr | ./tbody/tr")
        if len(rows) < 2:
            continue
        first = clean(rows[0].text_content())
        if "考级课程" not in first:
            continue

        for tr in rows[2:]:
            cells = [clean(c.text_content()) for c in tr.xpath("./td | ./th")]
            if not any(cells):
                continue
            if len(cells) >= 9:
                rows_out.append({
                    "no": cells[0], "name": cells[1],
                    "score_written": cells[2], "score_machine": cells[3],
                    "score_total": cells[4],
                    "level_written": cells[5], "level_machine": cells[6],
                    "level_total": cells[7],
                    "date": cells[8],
                })
            elif len(cells) >= 3:
                rows_out.append({
                    "no": cells[0], "name": cells[1],
                    "score_written": "", "score_machine": "",
                    "score_total": cells[2],
                    "level_written": "", "level_machine": "",
                    "level_total": "", "date": cells[-1],
                })
    return dedupe(rows_out, keys=("name", "date", "score_total", "level_total"))


# ----------------------------------------------------------------- 学期
WEEK_DATE_RE = re.compile(
    r"第(\d+)周\s*(\d{4})-(\d{2})-(\d{2})日至(\d{4})-(\d{2})-(\d{2})日")


def parse_semester_info(body):
    """从课表页读出：当前学年学期、可选学期、每周的起止日期、第一周周一

    教务页自带 ``select#xnxq01id`` 与「第N周 2026-09-06日至2026-09-12日」，
    所以学期和开学日期都不用写死。
    """
    info = {"current": "", "options": [], "week_start": {},
            "first_monday": "", "first_week_start": ""}
    if not body:
        return info
    try:
        doc = LH.fromstring(body)
    except Exception:
        return info

    for opt in doc.xpath("//select[@id='xnxq01id']//option"
                         " | //select[@name='xnxq01id']//option"):
        value = clean(opt.get("value") or "")
        if not value:
            continue
        info["options"].append(value)
        if opt.get("selected") is not None:
            info["current"] = value
    if not info["current"] and info["options"]:
        info["current"] = info["options"][0]

    text = re.sub(r"<[^>]+>", " ", body).replace("&nbsp;", " ")
    for m in WEEK_DATE_RE.finditer(text):
        week = int(m.group(1))
        start = "%s-%s-%s" % (m.group(2), m.group(3), m.group(4))
        end = "%s-%s-%s" % (m.group(5), m.group(6), m.group(7))
        info["week_start"][week] = {"start": start, "end": end}

    first = info["week_start"].get(1)
    if first:
        from datetime import date, timedelta
        d = date(int(first["start"][:4]), int(first["start"][5:7]),
                 int(first["start"][8:10]))
        monday = d + timedelta(days=1) if d.weekday() == 6 \
            else d - timedelta(days=d.weekday())
        info["first_week_start"] = first["start"]
        info["first_monday"] = monday.strftime("%Y%m%d")
    return info

