"""
Instructions:
- Implement the following functions:
    * add_user(username,password,role)
    * remove_user(username)
    * get_all_users()
- Use UserData and UserRole from models/auth_models.
- In get_all_users, return a list of UserData, but with passwords removed.
- Use auth/hash_password(password, salt) for password hashing.
- Define response models for add_user and remove_user.
- Call database_reading.py for database operations.

## Cohort addition and removal
- Use the Cohort dataclass from models/cohort_models.py.
- Use database_management.py for adding and removing cohorts.
- Define response models for add_cohort and remove_cohort, pass errors to the api layer.
- Existence checks for cohorts should be done in the database_reading functions, a value error should be raised if the cohort already exists or does not exist.
- All errors should be handled by the caller
- Do not remove these instructions.
"""

import json
import uuid
from typing import List, Optional
from datetime import datetime
from dataclasses import dataclass

from streamlit import write

from models.auth_models import UserData, UserRole, AddUserResponse
from models.cohort_models import Cohort
from database.database_reading import (
    read_all_user_data,
    get_user_data_by_username
)
from database.database_writing import erase_user_by_username, write_new_user
from database.database_management import add_cohort_database, remove_cohort_database
from reports.data_formatting import format_user_role
from services.auth import hash_password


def add_user(username: str, password: str, role: UserRole = UserRole.USER) -> AddUserResponse:
    """
    Add a new user to the system.
    
    Args:
        username (str): Username for the new user
        password (str): Plain text password for the new user
        role (UserRole): Role for the new user (default: USER)
        
    Returns:
        AddUserResponse: Response with user UUID
    """
    # Hash the password
    password_salt = uuid.uuid4().hex  # Generate a random salt
    password_hash = hash_password(password, password_salt)
    
    # Generate UUID for the new user
    user_uuid = str(uuid.uuid4())
    
    # Create user data object
    user_data = UserData(
        uuid=user_uuid,
        username=username,
        password_hash=password_hash,
        password_salt=password_salt,
        role=role,
        created_at=datetime.now()
    )
    
    # Create user in database
    write_new_user(user_data)
    # ValueError will be raised if username already exists
    
    return AddUserResponse(user_uuid=user_uuid)


def remove_user(username: str) -> None:
    """
    Remove a user from the system by username.
    
    Args:
        username (str): Username of the user to remove
    """
    # Remove user by username, will raise ValueError if user does not exist
    erase_user_by_username(username)


def get_all_users() -> List[UserData]:
    """
    Get all users data.
    
    Returns:
        List[UserData]: List of user data
    """
    return read_all_user_data()

def get_all_users_safe_json() -> str:
    """
    Get all users in JSON format with passwords removed.
    
    Returns:
        List[dict]: List of user data dictionaries with passwords removed
    """
    users = read_all_user_data()
    safe_users = []
    for user in users:
        safe_user = {
            "uuid": user.uuid,
            "username": user.username,
            "role": format_user_role(user.role),  
            "created_at": user.created_at.isoformat()
        }
        safe_users.append(safe_user)
        
    return json.dumps(safe_users, ensure_ascii=False)