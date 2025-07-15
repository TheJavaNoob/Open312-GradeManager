from typing import List, Optional
from urllib import parse

from streamlit import form

from database.database_reading import (
    read_all_exam_info,
    read_exam_info_by_id,
    read_score_types_by_exam_id,
    open_db
)
from models.grades_models import ExamInfo
from reports.data_formatting import (
    format_grade_level,
    format_included_subjects
)

def get_all_exam_info(cohort_id:str) -> List[ExamInfo]:
    with open_db(cohort_id):
        return read_all_exam_info()
    
def get_formatted_exam_info_table(cohort_id: str) -> list[dict]:
    ret = []
    with open_db(cohort_id):
        exams:list[ExamInfo] = read_all_exam_info()
        for exam in exams:
            score_types = read_score_types_by_exam_id(exam.id)
            formatted_exam = {
                "id": exam.id,
                "name": exam.name,
                "date": exam.exam_date.strftime("%Y-%m-%d") if exam.exam_date else "未设置",
                "grade_level": format_grade_level(exam.grade_level),
                "subjects": format_included_subjects(score_types),
                "has_subject_selection": "是" if exam.has_subject_selection else "否",
                "creator": exam.creator,
                "created_at": exam.created_at.strftime("%Y-%m-%d") if exam.created_at else "",
            }
            ret.append(formatted_exam)
    return ret

def get_exam_info_by_id(cohort_id:str, exam_id: int) -> Optional[ExamInfo]:
    with open_db(cohort_id):
        return read_exam_info_by_id(exam_id)