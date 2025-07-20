from datetime import datetime
import os
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from database.database_writing import debug_erase_everything, erase_exam_by_id
from database.database_conn import open_db
from reports.data_preprocessing import preprocess_and_save_data
from reports.excel_reading import read_excel_file


#open the database connection
cohort_id = "2025g"

mock_excel_path = "temp_data/mock/mock_normalized_oneclass.xlsx"
mock_exam_name = "测试单班级表"
mock_exam_date = datetime.now().isoformat()
mock_creator = "林昊翔"

df_raw = read_excel_file(mock_excel_path)

with open_db(cohort_id):
    # debug_erase_everything()
    # erase_exam_by_id(3)  # Ensure no conflicts with existing exam IDs
    preprocess_and_save_data(df_raw, mock_exam_name, mock_exam_date, mock_creator)