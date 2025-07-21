"""
Instructions:
- Write the services/cohorts.py file to manage cohort-related operations.
- Use the Cohort dataclass from models/cohort_models.py.
- Define a map(user_id, cohort_id) for current cohort lookup
- Write select_cohort, get_current_cohort functions.
- Define response models for cohort operations.
"""

from typing import Optional, Dict, List
from dataclasses import dataclass
import json
from matplotlib.style import available
from sympy import im

from database.database_conn import open_db
from database.database_reading import read_all_classes, read_cohort_name_by_id
from models.cohort_models import Cohort
from database.database_management import add_cohort_database, remove_cohort_database, read_all_cohorts
from models.grades_models import Class  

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