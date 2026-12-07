# -*- coding: utf-8 -*-
"""解析器自测：用中南真实结构的强智 HTML（含隐藏 kbcontent）验证

    python tests/test_parser.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from internal.calendar import exporter as E   # noqa: E402
from internal.campus import parser as P       # noqa: E402

FAKE_CLOCK = {
    "origin": "test",
    "blocks": {
        "01-02": ["08:00", "09:40"],
        "07-08": ["16:00", "17:40"],
    },
}

SEM_SAMPLE = """<select name="xnxq01id" id="xnxq01id">
  <option value="2026-2027-2">2026-2027-2</option>
  <option value="2026-2027-1" selected="selected">2026-2027-1</option>
</select>
<table id="kbtable"><tr>
  <td>第1周&nbsp;2026-09-06日至2026-09-12日</td>
  <td>第2周&nbsp;2026-09-13日至2026-09-19日</td>
</tr></table>
"""

SAMPLE = """
<html><body><table id="kbtable" class="Nsb_r_list Nsb_table">
<tr><th></th><th>星期日</th><th>星期一</th><th>星期二</th>
    <th>星期三</th><th>星期四</th><th>星期五</th><th>星期六</th></tr>
<tr>
  <th>1－2&nbsp;</th>
  <td><div id="H-1-1" class="kbcontent1">&nbsp;</div>
      <div id="H-1-2" style="display:none" class="kbcontent">&nbsp;</div></td>
  <td>
    <div id="H-2-1" class="kbcontent1">新媒体与社会<br/><font title='周次(节次)'>2-4,8(周)</font><br/><font title='教室'>A座124</font><br/>----------------------<br>高等数学D<br/><font title='周次(节次)'>9-16(周)</font><br/><font title='教室'>C座304</font><br/></div>
    <div id="H-2-2" style="display:none" class="kbcontent">新媒体与社会<br/><font title='老师'>冯杰[副教授],孙桥[特聘副教授]</font><br/><font title='周次(节次)'>2-4,8(周)</font><br/><font title='教室'>A座124</font><br/>---------------------<br>高等数学D<br/><font title='老师'>运东方[助理研究员]</font><br/><font title='周次(节次)'>9-16(周)</font><br/><font title='教室'>C座304</font><br/></div>
  </td>
  <td><div id="H-3-1" class="kbcontent1">&nbsp;</div>
      <div id="H-3-2" style="display:none" class="kbcontent">&nbsp;</div></td>
  <td><div id="H-4-1" class="kbcontent1">&nbsp;</div>
      <div id="H-4-2" style="display:none" class="kbcontent">&nbsp;</div></td>
  <td><div id="H-5-1" class="kbcontent1">&nbsp;</div>
      <div id="H-5-2" style="display:none" class="kbcontent">&nbsp;</div></td>
  <td><div id="H-6-1" class="kbcontent1">&nbsp;</div>
      <div id="H-6-2" style="display:none" class="kbcontent">&nbsp;</div></td>
  <td><div id="H-7-1" class="kbcontent1">&nbsp;</div>
      <div id="H-7-2" style="display:none" class="kbcontent">&nbsp;</div></td>
</tr>
<tr>
  <th>7－8&nbsp;</th>
  <td><div id="K-1-1" class="kbcontent1">&nbsp;</div>
      <div id="K-1-2" style="display:none" class="kbcontent">&nbsp;</div></td>
  <td>
    <div id="K-2-1" class="kbcontent1">大学生心理健康教育（一）<br/><font title='周次(节次)'>10-17(单周)</font><br/><font title='教室'>C座508</font><br/></div>
    <div id="K-2-2" style="display:none" class="kbcontent">大学生心理健康教育（一）<br/><font title='老师'>刘伟[教授]</font><br/><font title='周次(节次)'>10-17(单周)</font><br/><font title='教室'>C座508</font><br/></div>
  </td>
  <td><div id="K-3-1" class="kbcontent1">&nbsp;</div>
      <div id="K-3-2" style="display:none" class="kbcontent">&nbsp;</div></td>
  <td><div id="K-4-1" class="kbcontent1">&nbsp;</div>
      <div id="K-4-2" style="display:none" class="kbcontent">&nbsp;</div></td>
  <td><div id="K-5-1" class="kbcontent1">&nbsp;</div>
      <div id="K-5-2" style="display:none" class="kbcontent">&nbsp;</div></td>
  <td><div id="K-6-1" class="kbcontent1">&nbsp;</div>
      <div id="K-6-2" style="display:none" class="kbcontent">&nbsp;</div></td>
  <td><div id="K-7-1" class="kbcontent1">&nbsp;</div>
      <div id="K-7-2" style="display:none" class="kbcontent">&nbsp;</div></td>
</tr>
<tr><th>备注:</th>
  <td colspan="7" align="left" style="color:red">军事技能 孙振宇 5-8周;<br/>军事理论 罗方禄 2-4,8-20周;<br/>
  <a onclick="JsMod('/jsxsd/view/xskb/xskb_tab.jsp')">点击查看实践实验课表</a></td></tr>
</table></body></html>
"""


KBXX_SAMPLE = r'''
[
 {"jc":2,"xq":2,"kcmc":"现代汉语（...","jx0404id":"1",
  "title":"课程名称：现代汉语（一）\n上课教师：陶瑷丽[副教授]\n周次：2-4,9-15(周)\n星期：星期一\n节次：0304节\n上课地点：B座217\n"},
 {"jc":4,"xq":2,"kcmc":"习近平新时...","jx0404id":"2",
  "title":"课程名称：习近平新时代中国特色社会主义思想概论\n上课教师：邢旭[讲师]\n周次：2-4,8-20(双周)\n星期：星期一\n节次：0708节\n上课地点：B座315\n"},
 {"jc":7,"xq":1,"kcmc":"军事技能 孙振宇 5-8周;","jx0404id":"3",
  "title":"军事技能 孙振宇 5-8周;军事理论 罗方禄 2-4,8-20周;"}
]
'''


EXAM_SAMPLE = """
<html><body>
<table id="dataList" class="Nsb_r_list Nsb_table">
<tr><td>序号</td><td>考试阶段</td><td>考试场次</td><td>课程编号</td><td>课程名称</td>
    <td>考试时间</td><td>考场</td><td>座位号</td><td>准考证号</td><td>备注说明</td><td>操作</td></tr>
<tr><td>1</td><td>期末</td><td>大学计算机基础06</td><td>950601T10</td><td>大学计算机基础</td>
    <td>2027-01-17 10:00~11:30</td><td>潇湘校区新校区综合实验楼机房415</td><td>46</td>
    <td></td><td></td><td>备注</td></tr>
<tr><td>2</td><td>期末</td><td>高等数学D01</td><td>130701T10</td><td>高等数学D</td>
    <td>2027-01-15 14:00~16:00</td><td>C座304</td><td>12</td>
    <td></td><td>闭卷</td><td>备注</td></tr>
</table>
</body></html>
"""


GRADE_SAMPLE = """
<html><body>
<table id="dataList" class="Nsb_r_list Nsb_table">
<tr><td></td><td>序号</td><td>初修学期</td><td>获得学期</td><td>课程</td><td>成绩</td>
    <td>学分</td><td>课程属性</td><td>课程性质</td><td>获得方式</td></tr>
<tr><td></td><td>1</td><td>2026-2027-1</td><td>2026-2027-1</td><td>军事理论</td><td>92</td>
    <td>2.0</td><td>必修</td><td>理论课</td><td>正常</td></tr>
<tr><td></td><td>2</td><td>2026-2027-1</td><td>2026-2027-1</td><td>体育（一）</td><td>优秀</td>
    <td>1.0</td><td>必修</td><td>实践课</td><td>正常</td></tr>
<tr><td></td><td>3</td><td>2026-2027-1</td><td>2026-2027-1</td><td>大学计算机基础</td><td>58</td>
    <td>3.0</td><td>必修</td><td>理论课</td><td>正常</td></tr>
</table>
</body></html>
"""


LEVEL_SAMPLE = """
<html><body>
<table id="dataList" class="Nsb_r_list Nsb_table">
<tr><td>序号</td><td>考级课程(等级)</td><td colspan="3">分数类成绩</td>
    <td colspan="3">等级类成绩</td><td>考级时间</td></tr>
<tr><td></td><td></td><td>笔试</td><td>机试</td><td>总成绩</td>
    <td>笔试</td><td>机试</td><td>总成绩</td><td></td></tr>
<tr><td>1</td><td>英语四级</td><td>480</td><td></td><td>480</td>
    <td>B</td><td></td><td>B</td><td>2026-12-12</td></tr>
<tr><td>2</td><td>全国计算机等级考试二级</td><td></td><td>88</td><td>88</td>
    <td>合格</td><td>合格</td><td>合格</td><td>2026-09-20</td></tr>
</table>
</body></html>
"""


def main():
    parsed = P.parse_all(SAMPLE)
    courses, remarks = parsed["courses"], parsed["remarks"]

    print(f"课程 {len(courses)} 条：")
    for c in courses:
        print(f"  {c['name']} | 周{c['day']} 第{c['sec']}节 | {c['weeks']} | "
              f"{c['teacher'] or '-'} | {c['room']} | {c['weeks_list']}")
    print(f"备注 {len(remarks)} 条：")
    for r in remarks:
        print(f"  {r['name']} | {r['teacher']} | {r['weeks']}")

    assert len(courses) == 3, courses
    assert len(remarks) == 2, remarks

    by_name = {c["name"]: c for c in courses}

    xmt = by_name["新媒体与社会"]
    assert xmt["day"] == 2 and xmt["sec"] == "01-02", xmt
    assert xmt["teacher"].startswith("冯杰"), xmt["teacher"]
    assert xmt["room"] == "A座124", xmt
    assert xmt["weeks_list"] == [2, 3, 4, 8], xmt["weeks_list"]

    gs = by_name["高等数学D"]
    assert gs["day"] == 2 and gs["teacher"] == "运东方[助理研究员]", gs
    assert gs["weeks_list"] == list(range(9, 17)), gs["weeks_list"]

    xl = by_name["大学生心理健康教育（一）"]
    assert xl["day"] == 2 and xl["sec"] == "07-08", xl
    assert xl["weeks_list"] == [11, 13, 15, 17], xl["weeks_list"]

    assert "点击查看" not in "".join(r["name"] for r in remarks)

    assert len(P.week_view(courses, 2)) == 1
    assert len(P.week_view(courses, 10)) == 1     # 第10周：只有高数；心理是单周
    assert len(P.week_view(courses, 11)) == 2     # 第11周：高数 + 心理

    out = E.export_all(courses, Path(__file__).parent / "_out", "20260907",
                       FAKE_CLOCK)
    ics = Path(out["ics"]).read_text(encoding="utf-8")
    assert "SUMMARY:新媒体与社会" in ics
    assert "TZID=Asia/Shanghai:20260915T080000" in ics, ics[:1200]
    assert "\r\n\r\n" not in ics, "ics 出现空行"
    print(f"\n导出 ✓ ics 事件 {ics.count('BEGIN:VEVENT')} 个")

    # 学期/开学日期也从页面读，不写死
    sem = P.parse_semester_info(SEM_SAMPLE)
    print(f"学期 {sem['current']} | 第一周 {sem['first_week_start']} "
          f"| 周一 {sem['first_monday']}")
    assert sem["current"] == "2026-2027-1", sem
    assert sem["options"] == ["2026-2027-2", "2026-2027-1"], sem["options"]
    assert sem["first_monday"] == "20260907", sem
    assert sem["week_start"][2]["start"] == "2026-09-13", sem

    # getKbxx.do 补充源：备注行必须被丢掉
    kbxx = P.parse_kbxx(KBXX_SAMPLE)
    print(f"getKbxx 解析 {len(kbxx)} 条："
          + ", ".join(f"{c['name']}(周{c['day']} {c['sec']})" for c in kbxx))
    assert len(kbxx) == 2, kbxx
    assert kbxx[0]["day"] == 1 and kbxx[0]["sec"] == "03-04", kbxx[0]
    assert kbxx[0]["teacher"].startswith("陶瑷丽"), kbxx[0]
    assert all("周;" not in c["name"] for c in kbxx)

    merged, added = P.merge_courses(list(courses), kbxx)
    print(f"合并后 {len(merged)} 条，新增 {added}")
    assert added == 2, "样例里这两门 HTML 没有，应该补进来"
    again, added2 = P.merge_courses(list(merged), kbxx)
    assert added2 == 0, "重复合并不应再新增"

    # 期末考试解析
    exams = P.parse_exams(EXAM_SAMPLE)
    print(f"\n考试 {len(exams)} 场：")
    for e in exams:
        print(f"  {e['date']} {e['start']}-{e['end']} {e['name']} @ {e['room']} 座{e['seat']}")
    assert len(exams) == 2, exams
    first = exams[0]
    assert first["name"] == "大学计算机基础", first
    assert first["date"] == "2027-01-17" and first["start"] == "10:00"
    assert first["end"] == "11:30", first
    assert first["seat"] == "46" and "机房415" in first["room"], first
    assert first["stage"] == "期末", first
    assert exams[1]["note"] == "闭卷", exams[1]

    date_str, start, end, start_text = P.parse_exam_time("2027-01-17 10:00~11:30")
    assert (date_str, start, end, start_text) == (
        "2027-01-17", "10:00", "11:30", "2027-01-17 10:00"), (date_str, start, end)
    print("考试时间解析 ✓")

    # 成绩解析 + 汇总
    grades = P.parse_grades(GRADE_SAMPLE)
    print(f"\n成绩 {len(grades)} 门：")
    for g in grades:
        print(f"  {g['term']} {g['name']} {g['score']} 学分{g['credit']} "
              f"(数值 {g['score_num']})")
    assert len(grades) == 3, grades
    assert grades[0]["name"] == "军事理论" and grades[0]["score_num"] == 92.0
    assert grades[1]["score_num"] == 95.0, "优秀应折算为 95"
    assert grades[0]["credit_num"] == 2.0 and grades[0]["nature"] == "理论课"

    summary = P.grade_summary(grades)
    print("  汇总:", summary)
    assert summary["count"] == 3
    assert summary["credits"] == 6.0, summary
    assert summary["failed"] == 1, summary
    # 加权：(92*2 + 95*1 + 58*3) / 6 = (184+95+174)/6 = 75.5
    assert summary["average"] == 75.5, summary
    print("成绩汇总 ✓")

    # 空表（还没出成绩）也要能解析
    assert P.parse_grades("<table id='dataList'><tr><td>课程</td><td>成绩</td></tr></table>") == []
    print("空成绩表 ✓")

    # 等级考试成绩（两级表头）
    levels = P.parse_level_exams(LEVEL_SAMPLE)
    print(f"\n等级考试 {len(levels)} 条：")
    for item in levels:
        print(f"  {item['name']} {item['date']} 总分{item['score_total']} "
              f"等级{item['level_total']}")
    assert len(levels) == 2, levels
    assert levels[0]["name"] == "英语四级", levels[0]
    assert levels[0]["score_total"] == "480" and levels[0]["level_total"] == "B"
    assert levels[0]["date"] == "2026-12-12"
    assert levels[1]["score_machine"] == "88", levels[1]
    assert P.parse_level_exams("<table><tr><td>x</td></tr></table>") == []
    print("等级考试解析 ✓")

    print("全部通过")


if __name__ == "__main__":
    main()
