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
from database.database_reading import read_all_classes
from models.cohort_models import Cohort
from database.database_management import add_cohort_database, remove_cohort_database, read_all_cohorts
from models.grades_models import Class

# Map to store current cohort assignments: user_id -> cohort_id
user_cohort_map: Dict[str, str] = {}

def select_cohort(username: str, cohort_id: str) -> str:
    """
    Assign a cohort to a user.
    
    Args:
        user_id: The ID of the user
        cohort_id: The ID of the cohort to assign
    
    Returns:
        The assigned cohort_id
    
    Raises:
        ValueError: If cohort_id not found
    """
    available_cohorts = read_all_cohorts()
    for cohort in available_cohorts:
        if cohort.id == cohort_id:
            user_cohort_map[username] = cohort_id
            return cohort_id
    
    raise ValueError(f"Cohort with ID '{cohort_id}' not found")        
    

def get_current_cohort_by_username(username: str) -> Cohort:
    """
    Get the current cohort for a user.
    
    Args:
        user_id: The ID of the user
    
    Returns:
        GetCurrentCohortResponse with cohort information
    
    Raises:
        ValueError: If no cohort assigned or assigned cohort not found
    """
    cohort_id = user_cohort_map.get(username)
    
    if not cohort_id:
        raise ValueError(f"No cohort assigned to user {username}")
    
    available_cohorts = read_all_cohorts() 
    for cohort in available_cohorts:
        if cohort.id == cohort_id:
            return cohort

    raise ValueError(f"Cohort with ID '{cohort_id}' not found for user {username}")

def get_all_cohorts() -> List[Cohort]:
    return read_all_cohorts()

def get_all_cohorts_as_json() -> str:
    return f"[{','.join(cohort.model_dump_json() for cohort in get_all_cohorts())}]"

def add_cohort(cohort_id: str, cohort_name: str) -> None:
    add_cohort_database(cohort_id, cohort_name)

def remove_cohort(cohort_id: str) -> None:
    """
    Remove a cohort from the system.
    
    Args:
        cohort_id (str): ID of the cohort to remove

    """
    remove_cohort_database(cohort_id)
    
def get_classes(cohort_id: str) -> List[Class]:
    with open_db(cohort_id):
        return read_all_classes()
    
def get_classes_as_json(cohort_id: str) -> str:
    classes = get_classes(cohort_id)
    return f"[{','.join(clazz.model_dump_json() for clazz in classes)}]"