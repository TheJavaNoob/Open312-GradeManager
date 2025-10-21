from models.exams_models import ExamInfo
from models.grades_models import *
import pandas as pd

# Combo-related functions
def get_elective_subjects_from_combo(combination: Combo) -> set[ScoreType]:
    """根据选科组合获取选考科目"""
    ret = set()
    
    if combination == Combo.NONE:
        return ret

    combo_value = combination.value if isinstance(combination, Combo) else combination
    for i in range(1, 10):
        if combo_value & (1 << i):
            ret.add(ScoreType(i))
            
    if len(ret) != 3:
        raise ValueError("选科组合数据不正确")
    
    return ret

def get_subjects_from_combo_and_grade_level(combo: Combo, grade_level: int) -> set[ScoreType]:
    """根据选科组合和年级获取所有科目，未选科则返回九科，初中则返回七科"""
    ret = {ScoreType.CHINESE, ScoreType.MATH, ScoreType.ENGLISH}

    if grade_level >= 4:
        if combo == Combo.NONE:
            for subject in range(4, 10):
                ret.add(ScoreType(subject))
        else:
            ret.update(get_elective_subjects_from_combo(combo))
    elif grade_level >= 1:
        ret.update({ScoreType.PHYSICS, ScoreType.CHEMISTRY, ScoreType.POLITICS, ScoreType.HISTORY})
    else:
        raise ValueError("无效的年级级别")
    
    return ret

def combo_has_subject(combo: Combo|int, subject: ScoreType) -> bool:
    """检查选科组合中是否包含指定科目"""
    if combo == Combo.NONE:
        return False
    
    if isinstance(combo, int):
        combo = Combo(combo)
        
    return (combo.value & (1 << subject.value)) > 0

def get_electives_set():
    return set([ScoreType.CHEMISTRY, ScoreType.BIOLOGY, ScoreType.POLITICS, ScoreType.GEOGRAPHY])

# Total-related functions
def get_total_score_type(combo: Combo|None, grade_level: int) -> ScoreType:
    """根据选科组合和年级获取总分类型"""
    if grade_level >= 4:
        if combo is None or combo == Combo.NONE:
            return ScoreType.TOTAL9
        else:
            return ScoreType.TOTAL6
    elif grade_level >= 1:
        return ScoreType.TOTAL7
    else:
        raise ValueError("无效的年级级别")
    
def is_total(score_type: ScoreType) -> bool:
    """检查是否为总分类型"""
    return ScoreType.TOTAL3 <= score_type <= ScoreType.TOTAL_INCOMPLETE

def is_subject(score_type: ScoreType) -> bool:
    """检查是否为单科类型"""
    return ScoreType.CHINESE <= score_type <= ScoreType.GEOGRAPHY or score_type >= ScoreType.ENGLISH_SPEAKING
    
def get_subjects_from_total(score_type: ScoreType, combo: Combo|None = None) -> set[ScoreType]:
    """根据总分类型和选科组合获取包含的科目"""
    if score_type == ScoreType.TOTAL3:
        return {ScoreType.CHINESE, ScoreType.MATH, ScoreType.ENGLISH}
    elif score_type == ScoreType.TOTAL4:
        base = {ScoreType.CHINESE, ScoreType.MATH, ScoreType.ENGLISH}
        if not combo or combo == Combo.NONE:
            return base.union({ScoreType.PHYSICS, ScoreType.HISTORY})
        if combo.value & (1 << ScoreType.PHYSICS):
            base.add(ScoreType.PHYSICS)
        else:
            base.add(ScoreType.HISTORY)
        return base
    elif score_type == ScoreType.TOTAL6:
        if not combo or combo == Combo.NONE:
            raise ValueError("未选科组合不存在六科总分")
        return get_elective_subjects_from_combo(combo)
    
    elif score_type == ScoreType.TOTAL3_PHYSICS:
        return {ScoreType.CHINESE, ScoreType.MATH, ScoreType.ENGLISH, ScoreType.PHYSICS}
    elif score_type == ScoreType.TOTAL3_HISTORY:
        return {ScoreType.CHINESE, ScoreType.MATH, ScoreType.ENGLISH, ScoreType.HISTORY}
    elif score_type == ScoreType.TOTAL9:
        return get_subjects_from_combo_and_grade_level(Combo.NONE, 4)
    elif score_type == ScoreType.TOTAL7:
        return get_subjects_from_combo_and_grade_level(Combo.NONE, 1)
    return set()

def infer_totals_included(exam_info:ExamInfo) -> set[ScoreType]:
    if exam_info.totals_included is not None:
        return exam_info.totals_included
    
    if not exam_info.subjects_included or len(exam_info.subjects_included) <= 1:
        return set()
    
    if exam_info.grade_level <= 3:
        if get_subjects_from_total(ScoreType.TOTAL7).issubset(exam_info.subjects_included):
            return {ScoreType.TOTAL7}
        else:
            return {ScoreType.TOTAL_INCOMPLETE}
    elif exam_info.has_subject_selection:
        if get_subjects_from_total(ScoreType.TOTAL9).issubset(exam_info.subjects_included):
            return {ScoreType.TOTAL6, ScoreType.TOTAL4, ScoreType.TOTAL3}
        elif get_subjects_from_total(ScoreType.TOTAL4).issubset(exam_info.subjects_included):
            return {ScoreType.TOTAL4, ScoreType.TOTAL3}
    else:
        if get_subjects_from_total(ScoreType.TOTAL9).issubset(exam_info.subjects_included):
            return {ScoreType.TOTAL9, ScoreType.TOTAL3_PHYSICS, ScoreType.TOTAL3_HISTORY, ScoreType.TOTAL3}
        elif get_subjects_from_total(ScoreType.TOTAL4).issubset(exam_info.subjects_included):
            return {ScoreType.TOTAL3_PHYSICS, ScoreType.TOTAL3_HISTORY, ScoreType.TOTAL3}
        
    if get_subjects_from_total(ScoreType.TOTAL3).issubset(exam_info.subjects_included):
        return {ScoreType.TOTAL3}

    return {ScoreType.TOTAL_INCOMPLETE}

def tocol(enum: ScoreType|StatisticType) -> str:
    return enum.name.lower()

def get_all_score_types_sorted(subjects_included: set[ScoreType], totals_included: set[ScoreType], include_misc_subjects=False) -> list[ScoreType]:
    if not include_misc_subjects:
        # Remove English Speaking
        subjects_included.discard(ScoreType.ENGLISH_SPEAKING)

    # Sort high to low
    return sorted(subjects_included.union(totals_included), key=lambda x: x.value, reverse=True)

# Misc-related functions
def remove_misc_subjects(subjects: set[ScoreType]) -> set[ScoreType]:
    """移除非学科类科目"""
    misc_subjects = {ScoreType.ENGLISH_SPEAKING}
    return subjects - misc_subjects

# Tag-related functions

def get_score_tag(exam_info:ExamInfo, score_type: ScoreType | str | None = None) -> str:
    do_use_original_scores = exam_info.do_use_original_scores
    has_subject_selection = exam_info.has_subject_selection
    
    if score_type is None:
        if do_use_original_scores or not has_subject_selection:
            return "original_score"
        return "normalized_score"
    
    if isinstance(score_type, ScoreType):# Fallback to int for compatibility
        if ScoreType.TOTAL3 <= score_type <= ScoreType.TOTAL_INCOMPLETE:
            return "total_score"
        
        if do_use_original_scores or not has_subject_selection:
            return "original_score"
        
        if score_type in {ScoreType.CHEMISTRY, ScoreType.BIOLOGY, ScoreType.POLITICS, ScoreType.GEOGRAPHY}:
            return "normalized_score"
    
    elif isinstance(score_type, str):
        if "total" in score_type:
            return "total_score"
        
        if do_use_original_scores or not has_subject_selection:
            return "original_score"
        
        if "chemistry" in score_type or "biology" in score_type or "politics" in score_type or "geography" in score_type:
            return "normalized_score"

    return "original_score"

def get_tag_value_dict():
    ret = {}
    # tag to StatisticType mapping
    ret.update({
        "original_score": StatisticType.ORIGINAL_SCORE,
        "normalized_score": StatisticType.NORMALIZED_SCORE
    })

    # tag to ScoreType mapping (lowercased name)
    for score_type in ScoreType:
        ret.update({
            score_type.name.lower(): score_type
        })
    
    return ret

# DataFrame-related functions
def series_or_item(series):
    """
    Helper function to return the only item when the series has only one item.
    This is to avoid assigning a Series to a single cell in DataFrame.
    """
    if isinstance(series, pd.Series) and len(series) == 1:
        return series.iloc[0]
    
    return series