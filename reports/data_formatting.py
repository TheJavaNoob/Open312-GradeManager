from typing import List
from models.grades_models import ScoreType, Combo
from models.subject_dataclass_helpers import get_subjects_from_total

def format_included_subjects(subject_ids: List[ScoreType]) -> str:
    if not subject_ids:
        return "无科目"
    subject_ids.sort()
    if subject_ids == get_subjects_from_total(ScoreType.TOTAL3, Combo.NONE):
        return "三科"
    elif subject_ids == get_subjects_from_total(ScoreType.TOTAL9, Combo.NONE):
        return "全部"
    elif subject_ids == get_subjects_from_total(ScoreType.TOTAL7, Combo.NONE):
        return "全部"
    elif subject_ids == [ScoreType.CHINESE, ScoreType.MATH, ScoreType.ENGLISH, ScoreType.PHYSICS, ScoreType.HISTORY]:
        return "四科"
    else:
        return "".join(format_subject_abbreviation(s) for s in subject_ids)
    
def format_subject_abbreviation(subject_id: ScoreType) -> str:
    """获取科目缩写"""
    subject_abbr = {
        ScoreType.CHINESE: "语",
        ScoreType.MATH: "数", 
        ScoreType.ENGLISH: "英",
        ScoreType.PHYSICS: "物",
        ScoreType.HISTORY: "历",
        ScoreType.CHEMISTRY: "化",
        ScoreType.BIOLOGY: "生",
        ScoreType.POLITICS: "政",
        ScoreType.GEOGRAPHY: "地",
    }
    return subject_abbr.get(subject_id, "")

def get_subject_abbr_lookup_dict() -> dict[str, ScoreType]:
    """获取所有科目缩写的字典"""
    return {format_subject_abbreviation(s): s for s in ScoreType if s < ScoreType.TOTAL3}

def format_combo_string(combo_id: Combo) -> str:
    """生成选科组合字符串"""
    combo_names = {
        Combo.NONE: "未选科",
        Combo.FKB: "物化生",
        Combo.FKG: "物化地",
        Combo.FKP: "物化政",
        Combo.FBG: "物生地",
        Combo.FBP: "物生政",
        Combo.FPG: "物政地",
        Combo.HKB: "历化生",
        Combo.HKG: "历化地",
        Combo.HKP: "历化政",
        Combo.HBG: "历生地",
        Combo.HBP: "历生政",
        Combo.HPG: "历政地",
    }
    return combo_names.get(combo_id, "未知")

def format_subject_name(subject_id: ScoreType) -> str:
    """获取科目名称"""
    subject_names = {
        ScoreType.CHINESE: "语文",
        ScoreType.MATH: "数学", 
        ScoreType.ENGLISH: "英语",
        ScoreType.PHYSICS: "物理",
        ScoreType.HISTORY: "历史",
        ScoreType.CHEMISTRY: "化学",
        ScoreType.BIOLOGY: "生物",
        ScoreType.POLITICS: "政治",
        ScoreType.GEOGRAPHY: "地理",
        ScoreType.TOTAL3: "三科总分",
        ScoreType.TOTAL4: "四科总分",
        ScoreType.TOTAL6: "六科总分",
        ScoreType.TOTAL3_PHYSICS: "3+物",
        ScoreType.TOTAL3_HISTORY: "3+历",
        ScoreType.TOTAL9: "九科总分",
        ScoreType.TOTAL7: "七科总分",
        ScoreType.TOTAL_INCOMPLETE: "总分",
    }
    return subject_names.get(subject_id, "未知科目")

def format_grade_level(grade_level: int) -> str:
    """格式化年级"""
    if grade_level == 0:
        return "未设置"
    elif grade_level == 1:
        return "初一"
    elif grade_level == 2:
        return "初二"
    elif grade_level == 3:
        return "初三"
    elif grade_level == 4:
        return "高一"
    elif grade_level == 5:
        return "高二"
    elif grade_level == 6:
        return "高三"
    else:
        return ""
    
def get_subject_name_lookup_dict() -> dict[str, ScoreType]:
    """获取所有科目名称的字典"""
    return {format_subject_name(s): s for s in ScoreType if s < ScoreType.TOTAL3}