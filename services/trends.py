import datetime
import json
from pathlib import Path
from typing import List
from flask import g
import pandas as pd
from pydantic import BaseModel
from xarray import corr

from database.database_conn import open_db
from database.database_reading import read_all_exam_info, read_exam_data_by_id, read_exam_info_by_id, read_score_types_by_exam_id, read_student_records_by_names_as_dict
from models.exams_models import ExamInfo
from models.grades_models import ScoreType, StatisticType, StudentRecord
from models.subject_dataclass_helpers import get_score_tag, get_subjects_from_combo_and_grade_level, get_subjects_from_total, infer_totals_included, tocol
from reports.data_analysis import analyze_data_for_trend
from reports.excel_writing import assemble_trends_workbook
from reports.sheet_generation import build_trend_dataframe

list_exam_data: list[tuple[pd.DataFrame, ExamInfo]] = []

def populate_exam_data_map(exam_ids:list[int]):
    global list_exam_data
    
    set_exam_ids = set([exam.id for _, exam in list_exam_data])
    
    # Read exam data from the database and cache it
    for exam_id in exam_ids:
        if not exam_id in set_exam_ids:
            df, exam_info = read_exam_data_by_id(exam_id)

            analyze_data_for_trend(df, exam_info)

            if df is not None and exam_info is not None:
                list_exam_data.append((df, exam_info))
                set_exam_ids.add(exam_id)

    # Delete exams that are not in the exam_ids list to avoid cache bloat
    list_exam_data = [item for item in list_exam_data if item[1].id in exam_ids]
    
    # Sort by exam date
    list_exam_data.sort(key=lambda x: x[1].exam_date)

def get_trends_report(cohort_id, student_names:list[str], exam_ids:list[int]) -> None:
    global list_exam_data
    
    with open_db(cohort_id):
        populate_exam_data_map(exam_ids)
        
        if not list_exam_data:
            raise ValueError("未能获取所选的考试数据")
        
        student_records = read_student_records_by_names_as_dict(student_names)

        list_trend_data: list[dict] = []
        for student_name in student_names:
            trend_data = {
                "student": student_records[student_name],
                "dataframe": build_trend_dataframe(list_exam_data, student_name)
            }
            list_trend_data.append(trend_data)

        wb = assemble_trends_workbook(list_trend_data)
    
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

def get_trends_data_as_json(cohort_id:str, student_names, exam_ids, score_type:ScoreType, statistic_type:StatisticType):
    global list_exam_data
    
    with open_db(cohort_id):
        populate_exam_data_map(exam_ids)
        
        if not list_exam_data:
            raise ValueError("未能获取所选的考试数据")
        
        list_trends_data = []
        for student_name in student_names:
            # Get the trend data for the student
            trends_data = {
                "student_name": student_name,
                "values": []
            }
            for exam_df, exam_info in list_exam_data:
                student_row = exam_df.loc[exam_df[("name", "")] == student_name]
                
                if student_row.empty:
                    trends_data["values"].append(None)
                    continue
                
                student_row = student_row.iloc[0]

                if statistic_type == StatisticType.ORIGINAL_SCORE:
                    statistic_type_str = get_score_tag(exam_info, score_type)
                else:
                    statistic_type_str = tocol(statistic_type)

                if (tocol(score_type), statistic_type_str) not in student_row or pd.isna(student_row.at[(tocol(score_type), statistic_type_str)]):
                    trends_data["values"].append(None)
                    continue

                trends_data["values"].append(student_row.at[(tocol(score_type), statistic_type_str)])

            list_trends_data.append(trends_data)

    return list_trends_data

def get_formatted_exam_trends_table(cohort_id: str) -> str:
    ret = []
    with open_db(cohort_id):
        exams:list[ExamInfo] = read_all_exam_info()
        for exam in exams:
            exam.subjects_included = read_score_types_by_exam_id(exam.id)
            
            formatted_exam = {
                "id": exam.id,
                "name": exam.name,
                "date": exam.exam_date.strftime("%Y-%m-%d"),
                # Below are NOT formatted for ease of reading
                "grade_level": exam.grade_level,
                "subjects": [subject.value for subject in exam.subjects_included],
                "totals": [total.value for total in infer_totals_included(exam)],
                "has_subject_selection": exam.has_subject_selection
            }
            ret.append(formatted_exam)
            
    return json.dumps(ret, ensure_ascii=False, indent=4)
