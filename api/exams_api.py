from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form
from typing import List

from api.auth_api import require_session
from services.auth import get_current_user
from services.cohorts import get_current_cohort_by_username
from services.exams import get_all_exam_info, get_exam_data_as_json, get_exam_info_by_id, upload_exam, delete_exam_by_id
from models.exams_models import ExamInfo, GetExamDataResponse, UploadExamResponse

router = APIRouter(prefix="/exams", tags=["Exams"])


@router.get("/get_exams", response_model=List[ExamInfo])
def get_all_exams_api(session_id: str = Depends(require_session)):
    try:
        user = get_current_user(session_id)
        cohort = get_current_cohort_by_username(user.username)
        return get_all_exam_info(cohort.id)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/get_exam/{exam_id}", response_model=ExamInfo)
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


@router.post("/upload", response_model=UploadExamResponse)
def upload_exam_api(
    file: UploadFile = File(...),
    exam_name: str = Form(...),
    exam_date: str = Form(...),
    session_id: str = Depends(require_session)
):
    try:
        user = get_current_user(session_id)
        cohort = get_current_cohort_by_username(user.username)
        
        if not file.filename or not file.filename.lower().endswith(('.xlsx', '.xls')):
            raise HTTPException(status_code=400, detail="只支持Excel文件格式(.xlsx, .xls)")
        
        result:UploadExamResponse = upload_exam(cohort.id, file, exam_name, exam_date, user.username)
        return result
    
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="文件未找到，尝试重新上传")
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.delete("/{exam_id}")
def delete_exam_api(exam_id: int, session_id: str = Depends(require_session)):
    try:
        user = get_current_user(session_id)
        cohort = get_current_cohort_by_username(user.username)
        
        delete_exam_by_id(cohort.id, exam_id)
        return {"message": "考试删除成功"}
    
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/get_exam_data/{exam_id}", response_model=GetExamDataResponse)
def get_exam_data_api(exam_id: int, 
                      do_use_original_scores: bool = False, 
                      session_id: str = Depends(require_session)):
    try:
        user = get_current_user(session_id)
        cohort = get_current_cohort_by_username(user.username)
        
        response = get_exam_data_as_json(cohort.id, exam_id, do_use_original_scores)
        return response
    
    except FileNotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))