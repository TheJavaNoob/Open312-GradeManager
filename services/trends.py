import datetime
from pathlib import Path
from flask import g
import pandas as pd

from database.database_conn import open_db
from database.database_reading import read_exam_data_by_id, read_exam_info_by_id, read_student_records_by_names_as_dict
from models.exams_models import ExamInfo
from models.grades_models import ScoreType, StatisticType, StudentRecord
from models.subject_dataclass_helpers import get_subjects_from_combo_and_grade_level, get_subjects_from_total, tocol
from reports.data_analysis import analyze_data_for_trend
from reports.excel_writing import assemble_trends_workbook
from reports.sheet_generation import build_trend_dataframe

list_exam_data: list[tuple[pd.DataFrame, ExamInfo]] = []

def populate_exam_data_map(exam_ids:list[int]):
    global list_exam_data
    
    # Read exam data from the database and cache it
    for exam_id in exam_ids:
        if exam_id not in list_exam_data:
            df, exam_info = read_exam_data_by_id(exam_id)

            analyze_data_for_trend(df, exam_info)

            if df is not None and exam_info is not None:
                list_exam_data.append((df, exam_info))

    # Delete exams that are not in the exam_ids list to avoid cache bloat
    list_exam_data = [item for item in list_exam_data if item[1].id in exam_ids]
    
    # Sort by exam date if exists, otherwise by exam ID
    list_exam_data.sort(key=lambda x: (x[1].exam_date if x[1].exam_date is not None else pd.Timestamp.min, x[1].id))

def get_trends_report(cohort_id, student_names:list[str], exam_ids:list[int]) -> None:
    global list_exam_data
    
    with open_db(cohort_id):
        populate_exam_data_map(exam_ids)
        
        if not list_exam_data:
            raise ValueError("未能获取所选的考试数据")
        
        grade_level = max(exam_info.grade_level for _, exam_info in list_exam_data)
        
        student_records = read_student_records_by_names_as_dict(student_names)

        list_trend_data: list[dict] = []
        for student_name in student_names:
            trend_data = {
                "student": student_records[student_name],
                "dataframe": build_trend_dataframe(list_exam_data, student_name)
            }
            list_trend_data.append(trend_data)

        wb = assemble_trends_workbook(list_trend_data, grade_level)
    
    # Save the workbook to a file
    output_dir = Path(__file__).parent.parent / "exports"
    output_dir.mkdir(parents=True, exist_ok=True)
    # Find the next available filename
    i = 1
    output_file = output_dir / f"成绩档案_{i}.xlsx"
    while output_file.exists():
        i += 1
        output_file = output_dir / f"成绩档案_{i}.xlsx"

    wb.save(output_file)

def extract_trend_from_data(student_name, exam_ids, score_type:ScoreType, statistic_type:StatisticType):
    global list_exam_data
    
    with open_db("2025g"):
        populate_exam_data_map(exam_ids)
        
        if not list_exam_data:
            raise ValueError("未能获取所选的考试数据")
        
        trend_data = []
        for exam_df, exam_info in list_exam_data:
            student_row = exam_df[("name","") == student_name]
            
            if student_row.empty:
                continue
            
            student_row = student_row.iloc[0]
            
            trend_data.append({
                "exam_name": exam_info.name,
                "value": student_row.at[(tocol(score_type), tocol(statistic_type))]
            })

    return trend_data