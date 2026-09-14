import pandas as pd
from models.auth_models import UserRole
from models.grades_models import ScoreType, Combo, StatisticType
from models.subject_dataclass_helpers import get_subjects_from_total, is_total, tocol

# Auth related formatting functions
def format_user_role(role: UserRole):
    """Format UserRole to string"""
    if role == UserRole.ADMIN:
        return "管理员"
    elif role == UserRole.USER:
        return "用户"
    else:
        return "未知"

def format_included_subjects(subject_ids: set[ScoreType]) -> str:
    if not subject_ids:
        return "无科目"
    if subject_ids == get_subjects_from_total(ScoreType.TOTAL3):
        return "三科"
    elif subject_ids == get_subjects_from_total(ScoreType.TOTAL9):
        # TOTAL6 is included here since all 9 subjects are included
        return "全部"
    elif subject_ids == get_subjects_from_total(ScoreType.TOTAL7):
        return "全部"
    elif subject_ids == get_subjects_from_total(ScoreType.TOTAL3_HISTORY) or\
            subject_ids == get_subjects_from_total(ScoreType.TOTAL3_PHYSICS):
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
        ScoreType.MAX_TOTAL_RANK: "总分排名",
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
        StatisticType.GRADE_CLASS_RANK: "级排名",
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

translation_dict = {}
def get_translation_dict():
    global translation_dict
    if translation_dict:
        return translation_dict
    
    """格式化表头字符串"""
    translation_dict = {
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
        "top_20p_percent": "前20%比",
        "bottom_20p_percent": "后20%比",
        "absence_subjects": "缺考科目"
    }
    for score_type in ScoreType:
        translation_dict[tocol(score_type)] = format_subject_name(score_type)
        
        # Below is special case for ranked subsheets
        if is_total(score_type):
            translation_dict[tocol(score_type) + "_total_score"] = format_subject_name(score_type)
            translation_dict[tocol(score_type) + "_grade_rank"] = f"{format_subject_name(score_type)[0:-2]}级排"
            translation_dict[tocol(score_type) + "_grade_rank_phys"] = f"{format_subject_name(score_type)[0:-2]}物理类级排"
            translation_dict[tocol(score_type) + "_grade_rank_hist"] = f"{format_subject_name(score_type)[0:-2]}历史类级排"
            translation_dict[tocol(score_type) + "_class_rank"] = f"{format_subject_name(score_type)[0:-2]}班排"
        else:
            translation_dict[tocol(score_type) + "_original_score"] = format_subject_name(score_type)
            translation_dict[tocol(score_type) + "_normalized_score"] = f"{format_subject_name(score_type)}赋分"
            translation_dict[tocol(score_type) + "_grade_rank"] = f"{format_subject_name(score_type)}级排"
            translation_dict[tocol(score_type) + "_class_rank"] = f"{format_subject_name(score_type)}班排"
            
    for statistics in StatisticType:
        translation_dict[tocol(statistics)] = format_statistic_name(statistics)
        
    return translation_dict
    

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
    
def format_table_data(df, exam_info, format_str):
    grade_level = exam_info.grade_level
    has_subject_selection = exam_info.has_subject_selection
    
    if ("student_number", "") in df.columns:
        df[("student_number", "")] = df.apply(
            lambda row: format_full_student_number(
                row[("class_id", "")], 
                row[("student_number", "")], 
                grade_level, 
                format_str
            ),
            axis=1
        )
    
    if has_subject_selection and ("subject_combination", "") in df.columns:
        df[("subject_combination", "")] = df[("subject_combination", "")].apply(
            lambda x: format_combo_string(Combo(x))
        )
    
    if ("class_id", "") in df.columns:
        df[("class_id", "")] = df[("class_id", "")].apply(
            lambda x: format_class_name(x)
        )

def format_full_student_number(class_id, student_number, grade_level, format_str):
    full_student_number = format_str
    if "cc" in format_str:
        class_id_2dig = str(class_id).zfill(2)
        full_student_number = full_student_number.replace("cc", class_id_2dig)
    if "ss" in format_str:
        student_number_2dig = str(student_number).zfill(2)
        full_student_number = full_student_number.replace("ss", student_number_2dig)
    
    if "gg" in format_str:
        grade_level_2dig = str(grade_level).zfill(2)
        full_student_number = full_student_number.replace("gg", grade_level_2dig)
    elif "g" in format_str:
        grade_level_1dig = str(grade_level)[-1]
        full_student_number = full_student_number.replace("g", grade_level_1dig)
    
    return full_student_number
