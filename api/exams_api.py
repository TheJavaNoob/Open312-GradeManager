from fastapi import APIRouter, Depends, HTTPException
from typing import List

from api.auth_api import require_session
from services.auth import get_current_user
from services.cohorts import get_current_cohort_by_username
from services.exams import get_all_exam_info, get_exam_info_by_id
from models.grades_models import ExamInfo

router = APIRouter()


@router.get("/exams", response_model=List[ExamInfo])
def get_all_exams_api(session_id: str = Depends(require_session)):
    try:
        user = get_current_user(session_id)
        cohort = get_current_cohort_by_username(user.username)
        return get_all_exam_info(cohort.id)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/exams/{exam_id}", response_model=ExamInfo)
def get_exam_by_id_api(exam_id: int, session_id: str = Depends(require_session)):
    try:
        user = get_current_user(session_id)
        cohort = get_current_cohort_by_username(user.username)
        exam = get_exam_info_by_id(cohort.id, exam_id)
        if exam is None:
            raise HTTPException(status_code=404, detail="考试不存在")
        return exam
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

