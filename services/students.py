"""
Instructions:
- Write the services/cohorts.py file to manage cohort-related operations.
- Use the Cohort dataclass from models/cohort_models.py.
- Define a map(user_id, cohort_id) for current cohort lookup
- Write select_cohort, get_current_cohort functions.
- Define response models for cohort operations.
"""

from typing import Optional, Dict, List
from pypinyin import lazy_pinyin, load_single_dict, Style
import pandas as pd

from database.database_conn import open_db
from database.database_reading import read_all_classes, read_all_students, read_cohort_name_by_id
from models.cohort_models import Cohort
from database.database_management import add_cohort_database, remove_cohort_database, read_all_cohorts
from models.grades_models import Class, StudentRecord
from reports.data_formatting import format_full_student_number  

def get_all_cohorts() -> List[Cohort]:
    return read_all_cohorts()

def get_all_cohorts_as_json() -> str:
    return f"[{','.join(cohort.model_dump_json() for cohort in get_all_cohorts())}]"

def add_cohort(cohort_id: str, cohort_name: str) -> None:
    add_cohort_database(cohort_id, cohort_name)

def remove_cohort(cohort_id: str) -> None:
    remove_cohort_database(cohort_id)
    
def get_cohort_by_id(cohort_id: str) -> Optional[Cohort]:

    cohort_name = read_cohort_name_by_id(cohort_id)
    if not cohort_name:
        return None
    return Cohort(
        id=cohort_id, 
        name=cohort_name
    )

def get_classes(cohort_id: str) -> List[Class]:
    with open_db(cohort_id):
        return read_all_classes()
    
def get_pinyin_translation_dict():
    return {
        "解": ["xie"],
        "区": ["ou"],
        "重": ["chong"],
        "曾": ["zeng"],
        "单": ["shan"],
        "查": ["zha"],
        "乐": ["yue"],
        "石": ["dan"],
        "缪": ["miao"],
        "贾": ["jia"],
        "任": ["ren"],
        "冼": ["xian"],
        "种": ["chong"],
        "华": ["hua"],
        "盖": ["ge"],
        "繁": ["po"],
        "秘": ["bi"],
        "折": ["she"],
        "句": ["gou"],
        "尉": ["yu"],
        "翟": ["zhi"],
        "覃": ["qin"],
        "隗": ["wei"],
        "仇": ["qiu"],
        "尹": ["yin"],
        "苟": ["gou"],
        "乐": ["yue"],
        "盛": ["sheng"]
    }
    
def get_all_students_formatted(cohort_id: str):
    with open_db(cohort_id):
        student_records = read_all_students()
        
    names_dict = get_pinyin_translation_dict()
    load_single_dict({ord(k): v[0] for k, v in names_dict.items()})
    
    data_list = []
    
    for student in student_records:
        # student.full_student_number = format_full_student_number(student.class_id, student.student_number, student.grade_level, "gccss")
        # student.name_pinyin = "".join(lazy_pinyin(student.name, style=Style.NORMAL))
        data_list.append({
            "value": student.id,
            "text": f"{student.name}({format_full_student_number(student.class_id, student.student_number, student.grade_level, 'gccss')})",
            "name_pinyin": "".join(lazy_pinyin(student.name, style=Style.NORMAL)),
            "class_id": student.class_id
        })
    return data_list