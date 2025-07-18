from models.grades_models import *

def get_elective_subjects_from_combo(combination: Combo) -> List[ScoreType]:
    """根据选科组合获取选考科目"""
    ret = []
    
    if combination == Combo.NONE:
        return ret

    combo_value = combination.value if isinstance(combination, Combo) else combination
    for i in range(1, 10):
        if combo_value & (1 << i):
            ret.append(ScoreType(i))
            
    if len(ret) != 3:
        raise ValueError("选科组合数据不正确")
    
    return ret

def get_subjects_from_combo_and_grade_level(combo: Combo, grade_level: int) -> List[ScoreType]:
    """根据选科组合和年级获取所有科目，未选科则返回九科，初中则返回七科"""
    ret = [ScoreType.CHINESE, ScoreType.MATH, ScoreType.ENGLISH]
    
    if grade_level >= 4:
        if combo == Combo.NONE:
            for subject in range(4, 10):
                ret.append(ScoreType(subject))
        else:
            ret.extend(get_elective_subjects_from_combo(combo))
    elif grade_level >= 1:
        ret.extend([ScoreType.PHYSICS, ScoreType.CHEMISTRY, ScoreType.POLITICS, ScoreType.HISTORY])
    else:
        raise ValueError("无效的年级级别")
    
    return ret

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
    
def get_subjects_from_total(score_type: ScoreType, combination: Combo) -> List[ScoreType]:
    """根据总分类型和选科组合获取包含的科目"""
    if score_type == ScoreType.TOTAL3:
        return [ScoreType.CHINESE, ScoreType.MATH, ScoreType.ENGLISH]
    elif score_type == ScoreType.TOTAL4:
        base = [ScoreType.CHINESE, ScoreType.MATH, ScoreType.ENGLISH]
        if combination == Combo.NONE:
            raise ValueError("未选科组合不存在四科总分")
        
        if combination.value & (1 << ScoreType.PHYSICS):
            base.append(ScoreType.PHYSICS)
        else:
            base.append(ScoreType.HISTORY)
        return base
    elif score_type == ScoreType.TOTAL6:
        if combination == Combo.NONE:
            raise ValueError("未选科组合不存在六科总分")
        
        return get_elective_subjects_from_combo(combination)
    elif score_type == ScoreType.TOTAL3_PHYSICS:
        return [ScoreType.CHINESE, ScoreType.MATH, ScoreType.ENGLISH, ScoreType.PHYSICS]
    elif score_type == ScoreType.TOTAL3_HISTORY:
        return [ScoreType.CHINESE, ScoreType.MATH, ScoreType.ENGLISH, ScoreType.HISTORY]
    elif score_type == ScoreType.TOTAL9:
        return [ScoreType(i) for i in range(1, 10)]  # 语数英物历化生政地
    elif score_type == ScoreType.TOTAL7:
        return [ScoreType.CHINESE, ScoreType.MATH, ScoreType.ENGLISH, 
                ScoreType.PHYSICS, ScoreType.CHEMISTRY, ScoreType.POLITICS, ScoreType.HISTORY]
    return []

def tocol(enum: ScoreType|StatisticType) -> str:
    return enum.name.lower()