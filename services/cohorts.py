"""
Instructions:
- Write the services/cohorts.py file to manage cohort-related operations.
- Use the Cohort dataclass from models/cohort_models.py.
- Define a map(user_id, cohort_id) for current cohort lookup
- Write select_cohort, get_current_cohort functions.
- Define response models for cohort operations.
"""

from typing import Optional, Dict
from dataclasses import dataclass
import json
from matplotlib.style import available

from models.cohort_models import Cohort
from database.database_management import add_cohort_database, remove_cohort_database, read_all_cohorts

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
    if cohort_id not in available_cohorts:
        raise ValueError(f"Cohort {cohort_id} not found")
    
    user_cohort_map[username] = cohort_id
    return cohort_id

def get_current_cohort(username: str) -> Cohort:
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
    cohort = available_cohorts.get(cohort_id)
    if not cohort:
        raise ValueError(f"Assigned cohort {cohort_id} not found in available cohorts")
    
    return cohort

def get_all_cohorts_dict() -> Dict[str, Cohort]:
    """
    Get all available cohorts.
    
    Returns:
        Dictionary of all available cohorts
    """
    return read_all_cohorts()

def get_all_cohorts_list_json() -> str:
    """
    Get all available cohorts in JSON format.
    
    Returns:
        JSON string of all available cohorts
    """
    cohorts = get_all_cohorts_dict()
    
    cohorts_json = [{
        "id": cohort.id,
        "name": cohort.name
    } for cohort in cohorts.values()]
    
    return json.dumps(cohorts_json, ensure_ascii=False)

def add_cohort(cohort_id: str, cohort_name: str) -> None:
    """
    Add a new cohort to the system.
    
    Args:
        cohort_id (str): ID for the new cohort
        cohort_name (str): Name for the new cohort
        
    """
    add_cohort_database(cohort_id, cohort_name)



def remove_cohort(cohort_id: str) -> None:
    """
    Remove a cohort from the system.
    
    Args:
        cohort_id (str): ID of the cohort to remove

    """
    remove_cohort_database(cohort_id)