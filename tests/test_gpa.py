# -*- coding: utf-8 -*-
"""GPA 换算自测（算法来自 izhx/CSU-GPA + Rafe-Mei/gpa-calculator-gui，均 MIT）

    python tests/test_gpa.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from internal import gpa   # noqa: E402

GRADES = [
    # 军事理论 92 分 2 学分
    {"name": "军事理论", "score": "92", "score_num": 92.0, "credit": "2.0", "credit_num": 2.0},
    # 体育 优秀 1 学分（等级→95）
    {"name": "体育（一）", "score": "优秀", "score_num": 95.0, "credit": "1.0", "credit_num": 1.0},
    # 高数 76 分 5 学分
    {"name": "高等数学D", "score": "76", "score_num": 76.0, "credit": "5.0", "credit_num": 5.0},
    # 挂科 58 分 3 学分
    {"name": "大学计算机基础", "score": "58", "score_num": 58.0, "credit": "3.0", "credit_num": 3.0},
]


def main():
    # 等级映射（照 CSU-GPA label_score）
    assert gpa.score_of("优") == 95
    assert gpa.score_of("优秀") == 95
    assert gpa.score_of("良") == 85
    assert gpa.score_of("中") == 75
    assert gpa.score_of("差") == 65
    assert gpa.score_of("及格") == 60
    assert gpa.score_of("不及格") == 0
    assert gpa.score_of("92") == 92.0
    assert gpa.score_of("缓考") is None
    assert gpa.score_of("") is None
    print("[✓] 等级映射")

    # 标准 4 分制（中南所用）
    assert [gpa.standard4(s) for s in (95, 90, 89, 80, 79, 70, 69, 60, 59, 0)] == \
        [4.0, 4.0, 3.0, 3.0, 2.0, 2.0, 1.0, 1.0, 0.0, 0.0]
    print("[✓] 标准 4.0")

    # 北大算法
    assert [gpa.pku4(s) for s in (90, 85, 84, 82, 81, 78, 77, 75, 74, 72,
                                  71, 68, 67, 64, 63, 60, 59)] == \
        [4.0, 3.7, 3.3, 3.3, 3.0, 3.0, 2.7, 2.7, 2.3, 2.3,
         2.0, 2.0, 1.5, 1.5, 1.0, 1.0, 0.0]
    print("[✓] 北大算法")

    # 北大公式：60 分 1.0，100 分 4.0，80 分 4-3*400/1600 = 3.25
    assert gpa.pku_formula(100) == 4.0
    assert gpa.pku_formula(60) == 1.0
    assert gpa.pku_formula(80) == 3.25
    assert gpa.pku_formula(59) == 0.0
    print("[✓] 北大公式")

    # 加权威 GPA
    # 标准4：92→4.0×2=8；95→4.0×1=4；76→2.0×5=10；58→0×3=0
    #        (8+4+10+0)/11 = 2.0
    s4 = gpa.weighted_gpa(GRADES, gpa.standard4)
    # 北大：92→4.0×2=8；95→4.0×1=4；76→2.7×5=13.5；58→0
    #        (8+4+13.5)/11 = 2.32
    p4 = gpa.weighted_gpa(GRADES, gpa.pku4)
    print(f"[✓] 加权 GPA  标准4={s4}  北大={p4}")
    assert s4 == 2.0, s4
    assert p4 == 2.32, p4

    summary = gpa.summary(GRADES)
    print("[✓] summary:", {k: summary[k] for k in ("count", "credits", "average", "failed")})
    assert summary["count"] == 4
    assert summary["credits"] == 11.0
    assert summary["failed"] == 1
    assert summary["average"] == round((92 * 2 + 95 * 1 + 76 * 5 + 58 * 3) / 11, 2)

    # 六个模型都有值，且每门课都挂了 gp
    assert set(summary["gpa"]) == {m["key"] for m in gpa.MODELS}, summary["gpa"]
    assert all(isinstance(v, float) for v in summary["gpa"].values()), summary["gpa"]
    print("[✓] 全部模型:", summary["gpa"])
    assert GRADES[0]["gp"]["standard4"] == 4.0
    assert GRADES[2]["gp"]["pku4"] == 2.7
    assert GRADES[3]["gp"]["linear5"] == 0.8

    # 空成绩不炸
    empty = gpa.summary([])
    assert empty["count"] == 0 and empty["average"] is None
    assert all(v is None for v in empty["gpa"].values()), empty["gpa"]
    print("[✓] 空成绩")

    # 只有学分、没有成绩的课不参与 GPA
    only_credit = [{"score": "缓考", "credit_num": 2.0}]
    assert gpa.weighted_gpa(only_credit, gpa.standard4) is None
    print("[✓] 缓考不计入")

    print("\n全部通过")


if __name__ == "__main__":
    main()
