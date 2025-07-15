from models.grades_models import *

def get_subjects_from_combo(combination: Combo) -> List[ScoreType]:
    """根据选科组合获取所有科目"""
    ret = [ScoreType.CHINESE, ScoreType.MATH, ScoreType.ENGLISH]
    
    if combination == Combo.NONE:
        return ret

    combo_value = combination.value
    for i in range(1, 10):
        if combo_value & (1 << i):
            ret.append(ScoreType(i))
    
    return ret
    


# 辅助函数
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
        
        return get_subjects_from_combo(combination)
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
