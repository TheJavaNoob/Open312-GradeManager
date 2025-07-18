from calendar import c
import json
from typing import List, Optional
import os
import shutil
from datetime import datetime
from fastapi import UploadFile
from pandas import read_excel

from database.database_reading import (
    read_all_exam_info,
    read_exam_data_by_id,
    read_exam_info_by_id,
    read_score_types_by_exam_id,
)
from database.database_writing import erase_exam_by_id
from models.exams_models import ExamInfo, GetExamDataResponse, UploadExamResponse
from reports.data_analysis import analyze_data
from reports.data_formatting import (
    format_grade_level,
    format_included_subjects,
    get_translation_dict
)
from database.database_conn import open_db
from reports.data_preprocessing import preprocess_and_save_data
from reports.excel_reading import read_excel_file

def get_all_exam_info(cohort_id:str) -> List[ExamInfo]:
    with open_db(cohort_id):
        return read_all_exam_info()
    
def get_all_exam_info_as_json(cohort_id: str) -> str:
    exams = get_all_exam_info(cohort_id)
    return json.dumps([exam.model_dump_json() for exam in exams], ensure_ascii=False)
    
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

def upload_exam(cohort_id: str, file: UploadFile, exam_name: str, exam_date: str, creator: str) -> UploadExamResponse:
    """
    Upload exam data from Excel file
    
    Args:
        cohort_id: 届别ID
        file: 上传的Excel文件
        exam_name: 考试名称，若为空则取文件名
        exam_date: 考试日期 (ISO 8601格式)
        creator: 创建人
    
    Returns:
        UploadExamResponse: 上传结果
    
    Raises:
        Exception: 上传过程中的各种错误
    """
    if not file.filename:
        raise ValueError("文件名不能为空")
    
    if not exam_name.strip():
        exam_name = os.path.splitext(file.filename)[0]
    
    uploads_dir = "uploads"
    os.makedirs(uploads_dir, exist_ok=True)
    
    filename = f"{datetime.now().strftime('%Y%m%d_%H%M%S')}_{file.filename}"
    file_path = os.path.join(uploads_dir, filename)
    with open(file_path, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)
    
    df_raw = read_excel_file(file_path)
    
    # 获取cohort_id并打开数据库
    with open_db(cohort_id):
        exam_id = preprocess_and_save_data(df_raw, exam_name, exam_date, creator)
        
        # Placeholder: Return success for now
        exam_id = 1  # This will be replaced with actual exam_id from preprocess_and_save_data
        
        return UploadExamResponse(
            exam_id=exam_id,
            message="考试数据上传成功"
        )

def delete_exam_by_id(cohort_id: str, exam_id: int) -> None:
    with open_db(cohort_id):
        erase_exam_by_id(exam_id)



def get_exam_data_as_json(cohort_id: str, exam_id: int, do_use_original_scores: bool) -> GetExamDataResponse:
    with open_db(cohort_id):
        df, exam_info, subjects_included = read_exam_data_by_id(exam_id)
        
        analyze_data(df, exam_info, set(subjects_included), do_use_original_scores)

        df_json, columns = convert_exam_data_to_json(df)
        return GetExamDataResponse(
            exam_info=exam_info.model_dump_json(),
            data=df_json,
            columns=columns
        )

def convert_exam_data_to_json(df):
    translation_dict = get_translation_dict()
    columns_dict = {}
    for top, sub in df.columns:
        if sub == "":
            # Top-level column directly
            columns_dict.setdefault("", []).append({
                "title": translation_dict.get(top, top),
                "field": f"{top}",
                "width": 80 if ("score" in top or "rank" in top) else 90  # Example width logic
            })
        else:
            # Nested column under top
            columns_dict.setdefault(top, []).append({
                "title": translation_dict.get(sub, sub),
                "field": f"{top}_{sub}",
                "width": 80 if ("score" in sub or "rank" in sub) else 90  # Example width logic
            })
    
    # Convert to Tabulator's nested columns format
    tabulator_columns = []
    for parent, children in columns_dict.items():
        if parent == "":
            # Top-level columns without nesting
            tabulator_columns.extend(children)
        else:
            # Nested columns
            tabulator_columns.append({
                "title": translation_dict.get(parent, parent),
                "columns": children
            })
    
    df.columns = [f"{col[0]}_{col[1]}" if col[1] else col[0] for col in df.columns]

    return df.to_json(orient="records", force_ascii=False), json.dumps(tabulator_columns, ensure_ascii=False)
