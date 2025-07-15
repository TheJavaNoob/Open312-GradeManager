"""
Instructions:
- Implement add_cohort_database and remove_cohort_database functions.
- Use the Cohort dataclass from models/cohort_models.py.
- In add_cohort_database, check if the cohort already exists and raise a ValueError if it does.
- If not, call database_init/init_cohort_database(cohort_id).
- The cohort databases are sqlite databases stored in data/cohorts.
- In remove_cohort_database, check if the cohort exists and raise a ValueError if it does not.
- Write get_all_cohorts, which goes through all cohort databases and returns a list of Cohort objects.
- Get the cohort name from database_reading/get_cohort_name_by_id(cohort_id) (not implemented yet).
- Do not remove these instructions.
"""

import os
import sqlite3
from pathlib import Path
from typing import Dict
from models.cohort_models import Cohort
from database.database_init import init_cohort_database
from database.database_reading import read_cohort_name_by_id

COHORTS_DATA_DIR = Path("data/cohorts")

def add_cohort_database(cohort_id: str, cohort_name: str) -> None:
    """
    Create a new cohort database if it doesn't already exist.
    
    Args:
        cohort_id: The unique identifier for the cohort
        
    Raises:
        ValueError: If the cohort already exists
    """
    # Ensure the cohorts directory exists
    COHORTS_DATA_DIR.mkdir(parents=True, exist_ok=True)
    
    # Check if cohort database already exists
    db_path = COHORTS_DATA_DIR / f"{cohort_id}.sqlite"
    if db_path.exists():
        raise ValueError(f"Cohort with ID '{cohort_id}' already exists")
    
    # Create and initialize the cohort database
    init_cohort_database(cohort_id, cohort_name)

def remove_cohort_database(cohort_id: str) -> None:
    """
    Remove an existing cohort database.
    
    Args:
        cohort_id: The unique identifier for the cohort
        
    Raises:
        ValueError: If the cohort does not exist
    """
    db_path = COHORTS_DATA_DIR / f"{cohort_id}.sqlite"
    
    if not db_path.exists():
        raise ValueError(f"Cohort with ID '{cohort_id}' does not exist")
    
    # Remove the database file
    db_path.unlink()

def read_all_cohorts() -> Dict[str, Cohort]:
    """
    Get all cohorts by scanning the cohort databases directory.
    
    Returns:
        Dictionary of Cohort objects with cohort_id as the key
    """
    cohorts = {}
    
    # Ensure the cohorts directory exists
    if not COHORTS_DATA_DIR.exists():
        return cohorts
    
    # Iterate through all sqlite files in the cohorts directory
    for db_file in COHORTS_DATA_DIR.glob("*.sqlite"):
        cohort_id = db_file.stem  # Get filename without extension
        print(f"Reading cohort {cohort_id} from {db_file}")
        try:
            # Get cohort name from database
            cohort_name = read_cohort_name_by_id(cohort_id) or cohort_id
            print(f"Cohort {cohort_id} has name '{cohort_name}'")
            cohorts[cohort_id] = Cohort(id=cohort_id, name=cohort_name)
        except Exception:
            # Skip cohorts that can't be read
            continue
    
    return cohorts