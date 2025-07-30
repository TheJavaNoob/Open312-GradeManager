from datetime import datetime
import os
import sqlite3
import sys
from pathlib import Path


sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from services.trends import get_trends_report
from database.database_reading import read_all_exam_info, read_cohort_name_by_id, read_exam_data_by_id


from database.database_conn import open_db

if True:
    with open_db("2025g"):
        exam_infos = read_all_exam_info()
        for exam_info in exam_infos:
            print(f"Exam ID: {exam_info.id}, Name: {exam_info.name}, Date: {exam_info.exam_date}")
        
    exam_ids = [2, 11]
    student_names = ["林昊翔", "黄乾钊", "蔡宛彤"]

    get_trends_report("2025g", student_names, exam_ids)