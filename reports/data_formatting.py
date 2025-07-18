import statistics
from typing import List
import pandas as pd
from models.grades_models import ScoreType, Combo, StatisticType
from models.subject_dataclass_helpers import get_subjects_from_total, tocol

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
        ScoreType.TOTAL3_PHYSICS: "3+物总分",
        ScoreType.TOTAL3_HISTORY: "3+历总分",
        ScoreType.TOTAL9: "九科总分",
        ScoreType.TOTAL7: "七科总分",
        ScoreType.TOTAL_INCOMPLETE: "总分",
        ScoreType.ENGLISH_SPEAKING: "英语听说",
    }
    return subject_names.get(subject_id, "未知科目")

def format_statistic_name(statistic_id: StatisticType) -> str:
    statistic_names = {
        StatisticType.ORIGINAL_SCORE: "原始分",
        StatisticType.NORMALIZED_SCORE: "赋分",
        StatisticType.CLASS_RANK: "班排名",
        StatisticType.GRADE_RANK: "级排名",
        StatisticType.DISTRICT_RANK: "区排名",
        StatisticType.CITY_RANK: "市排名",
        StatisticType.MEAN: "平均分",
        StatisticType.MEDIAN: "中位数",
        StatisticType.RANGE: "极差",
        StatisticType.STD: "标准差",
        StatisticType.AVERAGE_RANK: "平均排名",
        StatisticType.GRADE_CLASS_RANK: "班在级中的排名",
        StatisticType.TOTAL_SCORE: "总分"
    }
    return statistic_names.get(statistic_id, "未知统计")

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

def format_class_name(class_id: int) -> str:
    if class_id == 0:
        return "全级"
    return f"{class_id}班"

def get_translation_dict():
    """格式化表头字符串"""
    header_map = {
        "name": "姓名",
        "student_number": "学号",
        "class_id": "班级",
        "subject_combination": "选科组合",
        "count": "人数",
        "mean": "平均分",
        "median": "中位数",
        "std": "标准差",
        "min": "最低分",
        "max": "最高分",
        "top_20p": "前20%",
        "bottom_20p": "后20%",
        "top_20p_percent": "前20%占比",
        "bottom_20p_percent": "后20%占比"
    }
    for subject in ScoreType:
        header_map[tocol(subject)] = format_subject_name(subject)
        
    for statistics in StatisticType:
        header_map[tocol(statistics)] = format_statistic_name(statistics)
        
    return header_map
    

def format_headers(df):
    """Format header for DataFrame 
    Note: input is multi-index DataFrame with two levels
    """
    translation_dict = {
        "": "",
        "name": "考试名称",
        "student_number": "学号",
        "class_id": "班级",
        "subject_combination": "选科组合",
        "count": "人数"
    }
    for subject in ScoreType:
        translation_dict[tocol(subject)] = format_subject_name(subject)

    new_columns = []
    for col in df.columns:
        if isinstance(col, tuple):
            new_col = (translation_dict.get(col[0], col[0]), translation_dict.get(col[1], col[1]))
        else:
            new_col = translation_dict.get(col, col)
        new_columns.append(new_col)
    df.columns = pd.MultiIndex.from_tuples(new_columns)