from datetime import datetime
from decimal import Decimal
from enum import IntEnum
from typing import List, Optional
from pydantic import BaseModel, Field

class ExamInfo(BaseModel):
    """
    Fields:
        id: int
        name: str
        exam_date: Optional[datetime]  # 考试日期
        grade_level: int
        has_subject_selection: bool
        creator: str
        created_at: Optional[datetime]
    """
    id: int
    name: str
    exam_date: Optional[datetime] = None  # 考试日期
    grade_level: int = Field(ge=1, le=6)  # 初一-高三为1-6
    has_subject_selection: bool = False
    creator: str
    created_at: Optional[datetime] = None  
    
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
        cutoff: Optional[int]
    """
    type: str  # "grade_rank" | "class_rank" | "subject_rank"
    cutoff: Optional[int] = None

# Response Models
class UploadExamResponse(BaseModel):
    """
    Fields:
        exam_id: int
        message: str
    """
    exam_id: int
    message: str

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