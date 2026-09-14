from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime
from decimal import Decimal
from enum import IntEnum

class ScoreType(IntEnum):
    """
    IntEnum:
        CHINESE = 1
        MATH = 2
        ENGLISH = 3
        PHYSICS = 4
        HISTORY = 5
        CHEMISTRY = 6
        BIOLOGY = 7
        POLITICS = 8
        GEOGRAPHY = 9
        TOTAL3 = 10
        TOTAL4 = 11
        TOTAL6 = 12
        TOTAL3_PHYSICS = 13
        TOTAL3_HISTORY = 14
        TOTAL9 = 15
        TOTAL7 = 16
        TOTAL_INCOMPLETE = 17
        MAX_TOTAL_RANK = 19
    """
    # 1-9: 单科
    CHINESE = 1      # 语文
    MATH = 2         # 数学
    ENGLISH = 3      # 英语，分数应当包括英语听说（若有）
    PHYSICS = 4      # 物理
    HISTORY = 5      # 历史
    CHEMISTRY = 6    # 化学
    BIOLOGY = 7      # 生物
    POLITICS = 8     # 政治
    GEOGRAPHY = 9    # 地理
    
    # 10-12: 按选科总分
    TOTAL3 = 10      # 三科总分
    TOTAL4 = 11      # 四科总分
    TOTAL6 = 12      # 六科总分
    
    # 13-16: 未选科情况
    TOTAL3_PHYSICS = 13   # 3+物
    TOTAL3_HISTORY = 14   # 3+历
    TOTAL9 = 15           # 九科总分
    TOTAL7 = 16           # 七科总分(初中)
    
    # 17: 不完整总分
    TOTAL_INCOMPLETE = 17  # 根据考试-科目连接表推理
    
    # 18：英语听说
    ENGLISH_SPEAKING = 18  # 英语听说

    # 19：趋势页专用，跨考试聚合六科/九科总分排名
    MAX_TOTAL_RANK = 19

def to_combo_id(subject_ids: List[int]) -> int:
    """
        Use binary representation to determine the subject combination
        combo_id = 2**(subject_id_1) | 2**(subject_id_2) | ...
    """
    combo_id = 0
    for subject_id in subject_ids:
        combo_id |= (1 << subject_id)
    
    return combo_id

class Combo(IntEnum):
    """
    IntEnum:
        NONE(未选科) = 0
        FKB(物化生) = 208
        FKG(物化地) = 592
        FKP(物化政) = 336
        FBG(物生地) = 656
        FBP(物生政) = 400
        FPG(物政地) = 784
        HKB(史化生) = 224
        HKG(史化地) = 608
        HKP(史化政) = 352
        HBG(史生地) = 672
        HBP(史生政) = 416
        HPG(史政地) = 800
    """
    NONE = 0     # 未选科
    FKB = to_combo_id([ScoreType.PHYSICS, ScoreType.CHEMISTRY, ScoreType.BIOLOGY])       # 物化生
    FKG = to_combo_id([ScoreType.PHYSICS, ScoreType.CHEMISTRY, ScoreType.GEOGRAPHY])     # 物化地
    FKP = to_combo_id([ScoreType.PHYSICS, ScoreType.CHEMISTRY, ScoreType.POLITICS])      # 物化政
    FBG = to_combo_id([ScoreType.PHYSICS, ScoreType.BIOLOGY, ScoreType.GEOGRAPHY])       # 物生地
    FBP = to_combo_id([ScoreType.PHYSICS, ScoreType.BIOLOGY, ScoreType.POLITICS])        # 物生政
    FPG = to_combo_id([ScoreType.PHYSICS, ScoreType.POLITICS, ScoreType.GEOGRAPHY])      # 物政地
    HKB = to_combo_id([ScoreType.HISTORY, ScoreType.CHEMISTRY, ScoreType.BIOLOGY])       # 历化生
    HKG = to_combo_id([ScoreType.HISTORY, ScoreType.CHEMISTRY, ScoreType.GEOGRAPHY])     # 历化地
    HKP = to_combo_id([ScoreType.HISTORY, ScoreType.CHEMISTRY, ScoreType.POLITICS])      # 历化政
    HBG = to_combo_id([ScoreType.HISTORY, ScoreType.BIOLOGY, ScoreType.GEOGRAPHY])       # 历生地
    HBP = to_combo_id([ScoreType.HISTORY, ScoreType.BIOLOGY, ScoreType.POLITICS])        # 历生政
    HPG = to_combo_id([ScoreType.HISTORY, ScoreType.POLITICS, ScoreType.GEOGRAPHY])      # 历政地
    

class StatisticType(IntEnum):
    """
    IntEnum:
        ORIGINAL_SCORE = 0
        NORMALIZED_SCORE = 1
        CLASS_RANK = 2
        GRADE_RANK = 3
        DISTRICT_RANK = 4
        CITY_RANK = 5
        MEAN = 6
        MEDIAN = 7
        RANGE = 8
        STANDARD_DEVIATION = 9
        AVERAGE_RANK = 10
        GRADE_CLASS_RANK = 11
    """
    ORIGINAL_SCORE = 0      # 原始分(存在考试记录表中)
    NORMALIZED_SCORE = 1    # 赋分后分数
    CLASS_RANK = 2          # 班排
    GRADE_RANK = 3          # 级排
    DISTRICT_RANK = 4       # 市/区排
    CITY_RANK = 5           # 市排
    MEAN = 6                # 均分
    MEDIAN = 7              # 中值
    RANGE = 8               # 极差
    STD = 9                 # 标准差
    AVERAGE_RANK = 10       # 平均位次
    GRADE_CLASS_RANK = 11   # 级内排名
    TOTAL_SCORE = 12        # 总分



class StudentRecord(BaseModel):
    """
    Fields:
        id: int
        person_id: int
        class_id: int
        student_number: int
        name: str
        subject_combination: Combo
        created_at: time
    """
    id: int
    person_id: int
    class_id: int = Field(ge=1, le=99)  # 2位班级号
    student_number: int = Field(ge=1, le=99)  # 2位班内学号
    name: str
    subject_combination: Combo = Combo.NONE  
    created_at: datetime
    full_student_number: Optional[str] = None
    name_pinyin: Optional[str] = None
    grade_level: int

class Person(BaseModel):
    """
    Fields:
        id: int
        name: str
        latest_record_id: int
    """
    id: int
    name: str
    latest_record_id: int

class GradeRecord(BaseModel):
    """
    Fields:
        id: int
        exam_id: int
        student_record_id: int
        subject_id: ScoreType
        score: Decimal
    """
    id: int
    exam_id: int
    student_record_id: int
    subject_id: ScoreType
    score: Decimal

class Class(BaseModel):
    """
    Fields:
        id: int
        name: str
    """
    id: int  # 班级id即x班
    name: str

class StatisticRecord(BaseModel):
    """
    Fields:
        id: int
        exam_id: int
        student_id: int
        score_type_id: ScoreType
        statistic_type_id: StatisticType
        value: Decimal
    """
    id: int
    exam_id: int
    student_id: int
    score_type_id: ScoreType
    statistic_type_id: StatisticType
    value: Decimal

class MissingRecord(BaseModel):
    """
    Fields:
        student_record_id: int
        score_type: ScoreType
    """
    student_record_id: int
    score_type: ScoreType
