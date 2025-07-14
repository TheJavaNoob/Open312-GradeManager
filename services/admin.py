"""
Instructions:
- Implement the following functions:
    * add_user(username,password,role)
    * remove_user(username)
    * get_all_users()
- Use UserData and UserRole from models/auth_models.
- In get_all_users, return a list of UserData, but with passwords removed.
- Use auth/hash_password(password, salt) for password hashing.
- Define response models for add_user and remove_user, handle errors appropriately.
- Call database_reading.py for database operations.
- Do not remove these instructions.
"""

import uuid
from typing import List, Optional
from datetime import datetime
from dataclasses import dataclass

from models.auth_models import UserData, UserRole, AddUserResponse, RemoveUserResponse
from database.database_reading import (
    read_all_user_data,
    create_user,
    remove_user as db_remove_user,
    get_user_data_by_username
)
from services.auth import hash_password


def add_user(username: str, password: str, role: UserRole = UserRole.USER) -> AddUserResponse:
    """
    Add a new user to the system.
    
    Args:
        username (str): Username for the new user
        password (str): Plain text password for the new user
        role (UserRole): Role for the new user (default: USER)
        
    Returns:
        AddUserResponse: Response with success status and details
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
    create_user(user_data)
    # ValueError will be raised if username already exists
    
    return AddUserResponse(
        success=True,
        message=f"用户 '{username}' 创建成功",
        user_uuid=user_uuid
    )


def remove_user(username: str) -> RemoveUserResponse:
    """
    Remove a user from the system by username.
    
    Args:
        username (str): Username of the user to remove
        
    Returns:
        RemoveUserResponse: Response with success status and details
    """
    # Get user data to find UUID
    user_data = get_user_data_by_username(username)
    if not user_data:
        raise ValueError(f"用户 '{username}' 不存在")
    
    # Remove user by UUID
    db_remove_user(user_data.uuid)
    
    return RemoveUserResponse(
        success=True,
        message=f"用户 '{username}' 删除成功"
    )


def get_all_users() -> List[UserData]:
    """
    Get all users with password information removed for security.
    
    Returns:
        List[UserData]: List of user data with passwords removed
    """
    users = read_all_user_data()
    
    # Remove password information for security
    safe_users = []
    for user in users:
        safe_user = UserData(
            uuid=user.uuid,
            username=user.username,
            password_hash="",  # Remove password hash
            password_salt="",  # Remove password salt
            role=user.role,
            created_at=user.created_at
        )
        safe_users.append(safe_user)
    
    return safe_users