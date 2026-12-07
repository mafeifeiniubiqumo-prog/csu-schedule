# -*- coding: utf-8 -*-
"""成绩 → GPA 换算

算法移植自两个 MIT 项目：
  * izhx/CSU-GPA  https://github.com/izhx/CSU-GPA
      中南大学同学做的换算网页，README 写明：「标准4分（中南大学所用）+ 北大算法」，
      等级成绩映射（优 95 / 良 85 / 中 75 / 差 65 / 及格 60 / 不及格 0）也照它。
  * Rafe-Mei/gpa-calculator-gui  https://github.com/Rafe-Mei/gpa-calculator-gui
      WES 近似、5.0 线性模型取自它 docs/ 里的对照表。

所有模型统一用学分加权：GPA = Σ(GP_i × C_i) / ΣC_i
"""
from internal import config as C

# 等级成绩 -> 百分制（照 CSU-GPA 的 label_score）
LABEL_SCORES = {
    "优": 95, "优秀": 95,
    "良": 85, "良好": 85,
    "中": 75, "中等": 75,
    "差": 65,
    "及格": 60, "合格": 60,
    "不及格": 0, "不合格": 0,
    "旷考": 0, "作弊": 0, "缺考": 0, "缓考": None,
}


def score_of(text):
    """把成绩文本转成百分制数值；转不出来返回 None"""
    if text is None:
        return None
    text = str(text).strip()
    if not text:
        return None
    try:
        return float(text)
    except ValueError:
        pass
    for key in sorted(LABEL_SCORES, key=len, reverse=True):
        if key in text:
            return LABEL_SCORES[key]
    return None


# ------------------------------------------------------------------ 模型
def standard4(score):
    """标准 4 分制（中南大学所用，照 CSU-GPA）"""
    if score >= 90:
        return 4.0
    if score >= 80:
        return 3.0
    if score >= 70:
        return 2.0
    if score >= 60:
        return 1.0
    return 0.0


def pku4(score):
    """北大算法（照 CSU-GPA）"""
    if score >= 90:
        return 4.0
    if score >= 85:
        return 3.7
    if score >= 82:
        return 3.3
    if score >= 78:
        return 3.0
    if score >= 75:
        return 2.7
    if score >= 72:
        return 2.3
    if score >= 68:
        return 2.0
    if score >= 64:
        return 1.5
    if score >= 60:
        return 1.0
    return 0.0


def pku_formula(score):
    """北大教务部 07 级后的连续公式：GP = 4 - 3(100-S)² / 1600"""
    if score < 60:
        return 0.0
    return round(4 - 3 * (100 - score) ** 2 / 1600, 2)


def wes4(score):
    """WES 近似（非官方）"""
    if score >= 85:
        return 4.0
    if score >= 75:
        return 3.0
    if score >= 60:
        return 2.0
    return 0.0


def uoft4(score):
    """UofT 4.0 分档"""
    table = [(85, 4.0), (80, 3.7), (77, 3.3), (73, 3.0), (70, 2.7),
             (67, 2.3), (63, 2.0), (60, 1.7), (57, 1.3), (53, 1.0), (50, 0.7)]
    for low, gp in table:
        if score >= low:
            return gp
    return 0.0


def linear5(score):
    """5.0 制线性：GP = max(0, (S - 50) / 10)"""
    return round(max(0.0, (score - 50) / 10), 2)


MODELS = [
    {"key": "standard4", "name": "标准 4.0（中南）", "scale": 4.0, "fn": standard4},
    {"key": "pku4", "name": "北大算法", "scale": 4.0, "fn": pku4},
    {"key": "pku_formula", "name": "北大公式", "scale": 4.0, "fn": pku_formula},
    {"key": "wes4", "name": "WES 近似", "scale": 4.0, "fn": wes4},
    {"key": "uoft4", "name": "UofT 4.0", "scale": 4.0, "fn": uoft4},
    {"key": "linear5", "name": "5.0 线性", "scale": 5.0, "fn": linear5},
]
MODEL_MAP = {m["key"]: m for m in MODELS}
DEFAULT_MODEL = C.GPA_MODEL if C.GPA_MODEL in MODEL_MAP else "standard4"


def model_meta():
    return [{"key": m["key"], "name": m["name"], "scale": m["scale"]}
            for m in MODELS]


# ------------------------------------------------------------------ 计算
def course_gp(grade, fn):
    """单门课的绩点；没有可换算成绩时返回 None"""
    score = grade.get("score_num")
    if score is None:
        score = score_of(grade.get("score"))
    if score is None:
        return None
    return fn(score)


def weighted_gpa(grades, fn, skip_zero_credit=False):
    """学分加权 GPA；没有可算的课返回 None"""
    total_weight = 0.0
    weighted = 0.0
    for g in grades:
        gp = course_gp(g, fn)
        if gp is None:
            continue
        credit = float(g.get("credit_num") or 0)
        if credit <= 0:
            if skip_zero_credit:
                continue
            credit = 1.0          # 学分缺失的课按 1 学分算，别丢掉
        weighted += gp * credit
        total_weight += credit
    if total_weight <= 0:
        return None
    return round(weighted / total_weight, 2)


def attach_gp(grades):
    """给每门课挂上各模型的绩点，前端切换模型不用重算"""
    for g in grades:
        g["gp"] = {m["key"]: course_gp(g, m["fn"]) for m in MODELS}
    return grades


def summary(grades):
    """统计 + 各模型 GPA"""
    total_credit = 0.0
    weighted = 0.0
    weight_sum = 0.0
    failed = 0
    for g in grades:
        credit = float(g.get("credit_num") or 0)
        total_credit += credit
        score = g.get("score_num")
        if score is None:
            score = score_of(g.get("score"))
            g["score_num"] = score
        if score is None:
            continue
        weight = credit if credit > 0 else 1.0
        weighted += score * weight
        weight_sum += weight
        if score < 60:
            failed += 1

    attach_gp(grades)
    return {
        "count": len(grades),
        "credits": round(total_credit, 1),
        "average": round(weighted / weight_sum, 2) if weight_sum else None,
        "failed": failed,
        "default_model": DEFAULT_MODEL,
        "gpa": {m["key"]: weighted_gpa(grades, m["fn"]) for m in MODELS},
        "models": model_meta(),
    }
