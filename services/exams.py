import json
from typing import List, Optional
import os
import shutil
from datetime import datetime
from fastapi import UploadFile
import pandas as pd
from pypinyin import load_single_dict, lazy_pinyin, Style

from database.database_reading import (
    read_all_exam_info,
    read_cohort_name_by_id,
    read_exam_data_by_id,
    read_exam_info_by_id,
    read_score_types_by_exam_id,
)
from database.database_writing import erase_exam_by_id, write_or_overwrite_exam_data
from models.exams_models import ExamDataUpdate, ExamInfo, GetExamDataResponse, SubsheetType, UploadExamResponse
from models.grades_models import Combo, ScoreType
from models.subject_dataclass_helpers import get_subjects_from_combo_and_grade_level, get_subjects_from_total, get_tag_value_dict, infer_totals_included, tocol
from reports.data_analysis import analyze_data
from reports.data_formatting import (
    format_combo_string,
    format_grade_level,
    format_included_subjects,
    format_subject_name,
    get_translation_dict
)
from database.database_conn import open_db
from reports.data_preprocessing import preprocess_and_save_data
from reports.excel_reading import read_excel_file
from reports.excel_writing import assemble_exam_workbook
from services.students import get_pinyin_translation_dict

def get_all_exam_info(cohort_id:str, sorted: bool=True) -> List[ExamInfo]:
    with open_db(cohort_id):
        exam_infos = read_all_exam_info()
        if exam_infos is None and sorted:
            exam_infos.sort(key=lambda x: x.exam_date, reverse=False)
            
        return exam_infos

def get_formatted_exam_info_table(cohort_id: str) -> list[dict]:
    ret = []
    with open_db(cohort_id):
        exams:list[ExamInfo] = read_all_exam_info()
        for exam in exams:
            score_types = read_score_types_by_exam_id(exam.id)
            formatted_exam = {
                "id": exam.id,
                "name": exam.name,
                "date": exam.exam_date.strftime("%Y-%m-%d"),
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
    
    with open_db(cohort_id):
        exam_id, subjects_included, updated_record_count, import_warnings = preprocess_and_save_data(df_raw, exam_name, exam_date, creator)

        response_str = f"考试数据上传成功：\n"
        response_str += f"发现科目：{'、 '.join([format_subject_name(subject) for subject in subjects_included])}，"
        response_str += f"更新了{updated_record_count}条学生信息。"
        
        return UploadExamResponse(
            exam_id=exam_id,
            message=response_str,
            warnings=import_warnings,
        )

def delete_exam_by_id(cohort_id: str, exam_id: int) -> None:
    with open_db(cohort_id):
        erase_exam_by_id(exam_id)

def get_exam_data_table(cohort_id: str, exam_id: int, do_use_original_scores: bool) -> GetExamDataResponse:
    with open_db(cohort_id):
        df, exam_info = read_exam_data_by_id(exam_id)

        add_row_warning_flags(df, exam_info)
        df = analyze_data(df, exam_info, drop_internal_data=False)["main"]

        df_json, columns = convert_exam_data_to_table(df)
        return GetExamDataResponse(
            exam_info=exam_info.model_dump_json(),
            data=df_json,
            columns=columns
        )


def add_row_warning_flags(df: pd.DataFrame, exam_info: ExamInfo) -> None:
    """标记网页中存在缺考或未知选科组合的学生行。"""
    subjects_included = exam_info.subjects_included or set()

    def row_needs_warning(row: pd.Series) -> bool:
        combo = Combo(int(row.at[("subject_combination", "")])) if ("subject_combination", "") in df.columns else Combo.NONE
        if exam_info.has_subject_selection and combo == Combo.NONE:
            return True

        if exam_info.has_subject_selection:
            subjects_expected = get_subjects_from_combo_and_grade_level(combo, exam_info.grade_level)
            subjects_expected = subjects_expected.intersection(subjects_included)
        else:
            subjects_expected = subjects_included

        for subject in subjects_expected:
            original_column = (tocol(subject), "original_score")
            normalized_column = (tocol(subject), "normalized_score")
            has_original_score = original_column in df.columns and pd.notna(row.at[original_column])
            has_normalized_score = normalized_column in df.columns and pd.notna(row.at[normalized_column])
            if not has_original_score and not has_normalized_score:
                return True
        return False

    df[("_has_row_warning", "")] = df.apply(row_needs_warning, axis=1).astype(bool)

def convert_exam_data_to_table(df):
    translation_dict = get_translation_dict()
    columns_dict = {}
    # Initialize column structure
    for top, sub in df.columns:
        if top.startswith("_"):
            # Hidden column for internal use
            continue
        
        if sub == "":
            # Top-level column directly
            columns_dict.setdefault("", []).append({
                "title": translation_dict.get(top, top),
                "field": f"{top}",
                "width": 80 if ("score" in top or "rank" in top) else 95
            })
        else:
            # Nested column under top
            columns_dict.setdefault(top, []).append({
                "title": translation_dict.get(sub, sub),
                "field": f"{top}:{sub}",
                "width": 80 if ("score" in sub or "rank" in sub) else 95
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
    
    # Add Pinyin column, not displayed in the table
    pinyin_dict = get_pinyin_translation_dict()
    load_single_dict({ord(k): v[0] for k, v in pinyin_dict.items()})
    df[("pinyin", "")] = df[("name", "")].apply(lambda x: "".join(lazy_pinyin(x, style=Style.NORMAL)) if isinstance(x, str) else "")
    
    df.columns = [f"{col[0]}:{col[1]}" if col[1] else col[0] for col in df.columns]

    return df.to_json(orient="records", force_ascii=False), json.dumps(tabulator_columns, ensure_ascii=False)

def export_exam_data_to_excel(cohort_id: str, 
                              exam_id: int, 
                              subsheets_included: list[SubsheetType],
                              do_use_original_scores: bool) -> str:
    
    # SubsheetType: name:str, cutoff:int
    
    with open_db(cohort_id):
        df, exam_info = read_exam_data_by_id(exam_id)
        
        exam_info.do_use_original_scores = do_use_original_scores
        
        df_dict = analyze_data(df, exam_info, subsheets_included, drop_internal_data=False)
        
        wb = assemble_exam_workbook(df_dict, read_cohort_name_by_id(cohort_id), exam_info)
        
        # Convert to Excel
        file_path = f"exports/{exam_info.name}.xlsx"
        if os.path.exists(file_path):
            os.remove(file_path)
            
        wb.save(file_path)
        
    return file_path

def get_all_combos():
    for combo in Combo:
        if combo != Combo.NONE:
            yield {
                "id": combo.value,
                "name": format_combo_string(combo)
            }

def edit_exam_data(cohort_id: str, exam_id: int, updated_records: List[ExamDataUpdate]) -> None:
    """
    updated_records: {
        "student_record_id": int,
        "field": str,  # e.g., "math:original_score"
        "new_value": float
    }
    """
    with open_db(cohort_id):
        for record in updated_records:
            student_record_id = record.student_record_id
            field = record.field
            new_value = record.new_value

            tag_val_dict = get_tag_value_dict()
            statistic_type, score_type = field.split(":")
            
            statistic_type_id = tag_val_dict.get(statistic_type, None)
            score_type_id = tag_val_dict.get(score_type, None)
            
            if statistic_type_id is None or score_type_id is None:
                raise ValueError(f"无法识别修改字段: {field}")
            print(f"Updating student_record_id={student_record_id}, score_type_id={score_type_id}, statistic_type_id={statistic_type_id} to new_value={new_value}")
            
            # write_or_overwrite_exam_data(
            #     exam_id, student_record_id, score_type_id, statistic_type_id, new_value
            # )
