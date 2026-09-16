from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field

from models.grades_models import ScoreType

class ExamInfo(BaseModel):
    """
    Fields:
        id: int
        name: str
        exam_date: datetime
        grade_level: int = Field(ge=1, le=6)  
        has_subject_selection: bool = False
        creator: str
        created_at: Optional[datetime] = None
        subjects_included: Optional[set[ScoreType]] = None
        totals_included: Optional[set[ScoreType]] = None
        do_use_original_scores: bool = False
    """
    id: int
    name: str
    exam_date: datetime
    grade_level: int = Field(ge=1, le=6)  # 初一-高三为1-6
    has_subject_selection: bool = False
    creator: str
    created_at: Optional[datetime] = None
    subjects_included: Optional[set[ScoreType]] = None  
    totals_included: Optional[set[ScoreType]] = None
    do_use_original_scores:bool = False
    
class ExamSubject(BaseModel):
    """
    Fields:
        exam_id: int
        subject_id: int
    """
    exam_id: int
    subject_id: int  # ScoreType值
    
class SubsheetType(BaseModel):
    """
    Fields:
        type: str
        class_id: Optional[int]
        cutoff: Optional[int]
    """
    subsheet_type: str  # "grade_totals_rank", "grade_subjects_rank", "class_ranks"
    class_id: Optional[int] = None  # 班级ID，仅在"grade_rank"和"class_rank"类型中使用
    cutoff: Optional[int] = None

# Request Models
class ExamDataUpdate(BaseModel):
    student_record_id: int
    field: str
    new_value: float = Field(ge=0, le=150, allow_inf_nan=False)

# Response Models
class UploadExamResponse(BaseModel):
    """
    Fields:
        exam_id: int
        message: str
    """
    exam_id: int
    message: str
    warnings: list[str] = Field(default_factory=list)

class GetExamDataResponse(BaseModel):
    """
    Fields:
        exam_info: str 
        data: str  
        columns: str  
    """
    exam_info: str
    data: str 
    columns: str 
