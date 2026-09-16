from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form
from fastapi.responses import FileResponse
from typing import List
from pydantic import BaseModel
import os

from api.auth_api import require_cohort, require_session
from models.grades_models import ScoreType, StatisticType
from services.auth import get_user_by_session_id
from services.exams import edit_exam_data, get_all_exam_info, get_exam_data_table, get_exam_info_by_id, upload_exam, delete_exam_by_id, export_exam_data_to_excel
from services.directories import EXPORTS_DIR
from models.exams_models import ExamDataUpdate, ExamInfo, GetExamDataResponse, UploadExamResponse, SubsheetType
from services.trends import get_radar_data, get_trends_data

router = APIRouter(prefix="/exams", tags=["Exams"])


@router.get("/get_exams", response_model=List[ExamInfo])
def get_all_exams_api(session_id: str = Depends(require_session), 
                      cohort_id: str = Depends(require_cohort)):
    try:
        return get_all_exam_info(cohort_id)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/get_exam/{exam_id}", response_model=ExamInfo)
def get_exam_by_id_api(exam_id: int, 
                       session_id: str = Depends(require_session), 
                       cohort_id: str = Depends(require_cohort)):
    try:
        exam = get_exam_info_by_id(cohort_id, exam_id)
        if exam is None:
            raise HTTPException(status_code=404, detail="考试不存在")
        return exam
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    
# No Model required because form data
@router.post("/upload", response_model=UploadExamResponse)
def upload_exam_api(
    file: UploadFile = File(...),
    exam_name: str = Form(...),
    exam_date: str = Form(...),
    session_id: str = Depends(require_session),
    cohort_id: str = Depends(require_cohort)
):
    try:
        user = get_user_by_session_id(session_id)
        
        if not file.filename or not file.filename.lower().endswith(('.xlsx', '.xls')):
            raise HTTPException(status_code=400, detail="只支持Excel文件格式(.xlsx, .xls)")

        result: UploadExamResponse = upload_exam(cohort_id, file, exam_name, exam_date, user.username)
        return result
    
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="文件未找到，请尝试重新上传")
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.delete("/{exam_id}")
def delete_exam_api(exam_id: int, 
                    session_id: str = Depends(require_session), 
                    cohort_id: str = Depends(require_cohort)):
    try:        
        delete_exam_by_id(cohort_id, exam_id)
        return {"message": "考试删除成功"}
    
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/get_exam_data/{exam_id}", response_model=GetExamDataResponse)
def get_exam_data_api(exam_id: int, 
                      do_use_original_scores: bool = False, 
                      session_id: str = Depends(require_session),
                      cohort_id: str = Depends(require_cohort)):
    try:
        
        response = get_exam_data_table(cohort_id, exam_id, do_use_original_scores)
        return response
    
    except FileNotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

class DownloadReportRequest(BaseModel):
    exam_id: int
    subsheets_included: List[SubsheetType]
    do_use_original_scores: bool = False

@router.post("/download_report/{exam_id}")
def download_exam_report_api(
    request: DownloadReportRequest,
    session_id: str = Depends(require_session),
    cohort_id: str = Depends(require_cohort)
):
    try:
        # Ensure exports directory exists
        exports_dir = EXPORTS_DIR
        exports_dir.mkdir(exist_ok=True)
        
        file_path = export_exam_data_to_excel(
            cohort_id=cohort_id,
            exam_id=request.exam_id,
            subsheets_included=request.subsheets_included,
            do_use_original_scores=request.do_use_original_scores
        )

        if not os.path.exists(file_path):
            raise HTTPException(status_code=500, detail="报告生成失败")
        
        filename = os.path.basename(file_path)
        
        return FileResponse(
            path=file_path,
            filename=filename,
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        )
        
    except FileNotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    
class GetTrendDataRequest(BaseModel):
    student_names: List[str]
    exam_ids: List[int]
    score_type: ScoreType
    statistic_type: StatisticType
    chart_type: int # 1 for line chart, 2 for radar chart

@router.post("/get_trends_data")
def get_trends_data_api(request: GetTrendDataRequest, 
                        session_id: str = Depends(require_session), 
                        cohort_id: str = Depends(require_cohort)):
    try:
        if request.chart_type == 1:
            response = get_trends_data(cohort_id, 
                                    request.student_names, 
                                    request.exam_ids, 
                                    request.score_type, 
                                    request.statistic_type)
        elif request.chart_type == 2:
            response = get_radar_data(cohort_id, 
                                    request.exam_ids, 
                                    request.student_names, 
                                    request.statistic_type)
        else:
            raise HTTPException(status_code=400, detail="无效的图表类型")

        return response

    except FileNotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))

class EditExamDataRequest(BaseModel):
    exam_id: int
    updates: List[ExamDataUpdate]
    
@router.post("/edit_exam_data/{exam_id}")
def edit_exam_data_api(exam_id: int,
                        request: EditExamDataRequest,
                        session_id: str = Depends(require_session), 
                        cohort_id: str = Depends(require_cohort)):
    try:
        if request.exam_id != exam_id:
            raise ValueError("请求路径与请求体中的考试ID不一致")

        updated_count = edit_exam_data(cohort_id, exam_id, request.updates)
        
        return {"message": "成绩更新成功", "updated_count": updated_count}
    
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
