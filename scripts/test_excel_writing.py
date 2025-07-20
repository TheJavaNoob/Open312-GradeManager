from datetime import datetime
import os
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from database.database_reading import read_all_exam_info, read_cohort_name_by_id, read_exam_data_by_id
from database.database_writing import erase_exam_by_id
from reports.data_analysis import analyze_data
from models.exams_models import SubsheetType


from database.database_conn import open_db
from reports.excel_writing import assemble_exam_workbook

if True:
    with open_db("2025g"):
        all_exam_infos = read_all_exam_info()
        for exam_info in all_exam_infos:
            print(f"Exam ID: {exam_info.id}, Name: {exam_info.name}")

        id = int(input("Enter exam ID to test: "))

        df, exam_info = read_exam_data_by_id(id)
        subsheets_included = [
            SubsheetType(subsheet_type="grade_totals_rank", cutoff=None),
            SubsheetType(subsheet_type="grade_subjects_rank", cutoff=None),
            SubsheetType(subsheet_type="class_ranks", class_id=2, cutoff=None),
        ]
        result_dfs = analyze_data(df, exam_info, subsheets_included)
        cohort_name = read_cohort_name_by_id("2025g")

        wb = assemble_exam_workbook(result_dfs, cohort_name, exam_info)

        output_dir = Path(__file__).parent.parent / "temp_data"
        output_dir.mkdir(parents=True, exist_ok=True)
        output_file = output_dir / "test_excel_gen2.xlsx"
        
        wb.save(output_file)