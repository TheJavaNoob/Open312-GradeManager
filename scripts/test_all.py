from datetime import datetime
import os
import pathlib
import sqlite3
import sys
from pathlib import Path


sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from models.exams_models import SubsheetType
from reports.data_analysis import analyze_data
from reports.excel_writing import assemble_exam_workbook
from database.database_reading import read_all_exam_info, read_cohort_name_by_id, read_exam_data_by_id
from database.database_writing import debug_erase_everything, erase_exam_by_id
from database.database_conn import open_db
from reports.data_preprocessing import preprocess_and_save_data
from reports.excel_reading import read_excel_file

cohort_id = "2025g"
do_write = False
do_read = False
exam_id = None
write_prefix = None
# Read args for: --erase, --write
if "--erase" in sys.argv:
    with open_db(cohort_id):
        debug_erase_everything()
if "--write" in sys.argv:
    do_write = True
    if sys.argv.index("--write") + 1 < len(sys.argv):
        write_prefix = sys.argv[sys.argv.index("--write") + 1]
if "--list" in sys.argv:
    with open_db(cohort_id):
        for exam_info in read_all_exam_info():
            print(f"Exam ID: {exam_info.id}, Name: {exam_info.name}")
    sys.exit(0)
if "--erase-exam" in sys.argv:
    exam_id = int(sys.argv[sys.argv.index("--erase-exam") + 1])
    with open_db(cohort_id):
        erase_exam_by_id(exam_id)
    sys.exit(0)
if "--read" in sys.argv:
    do_read = True
    exam_id = int(sys.argv[sys.argv.index("--read") + 1])
    
# List all files in the mock data directory and sort by filename
files_sorted = sorted(pathlib.Path("temp_data/mock").iterdir(), key=lambda f: f.name)

for file in files_sorted:
    # if file.endswith(".xlsx") and file.startswith("测试"):
    if file.suffix == ".xlsx" and "测试" in file.name and not "~" in file.name:
        if not do_write:
            break
        
        if write_prefix is not None and not file.name.startswith(write_prefix):
            continue
        
        print(f"Processing file: {file.name}")
        mock_exam_name = file.stem
        mock_exam_date = datetime(2024, 5, 10)
        #datetime.now().isoformat()
        mock_creator = "林昊翔"

        print(file.as_posix())
        df_raw = read_excel_file(file.as_posix())

        with open_db(cohort_id):
            preprocess_and_save_data(df_raw, mock_exam_name, mock_exam_date, mock_creator)

if not do_read:
    sys.exit(0)
with open_db(cohort_id):
    for exam_info in read_all_exam_info():
        print(f"Exam ID: {exam_info.id}, Name: {exam_info.name}")
        
        if exam_id is not None and exam_info.id != exam_id:
            continue
        
        df, exam_info = read_exam_data_by_id(exam_info.id)
        
        subsheets_included = [
            SubsheetType(subsheet_type="grade_totals_rank", cutoff=None),
            SubsheetType(subsheet_type="grade_subjects_rank", cutoff=None),
            SubsheetType(subsheet_type="class_ranks", class_id=2, cutoff=None),
        ]
        
        result_dfs = analyze_data(df, exam_info, subsheets_included)
        cohort_name = read_cohort_name_by_id(cohort_id)

        wb = assemble_exam_workbook(result_dfs, cohort_name, exam_info)

        output_dir = Path(__file__).parent.parent / "temp_data" / "output"
        output_dir.mkdir(parents=True, exist_ok=True)
        output_file = output_dir / f"{exam_info.name}_output.xlsx"
        
        wb.save(output_file)