"""
Instructions:
- Implement the following functions according to database_init.py and auth_models.py
    * read_all_user_data() -> [user_data]
    * create_user(user)
    * remove_user(user_uuid)
    * get_user_data_by_username(username) -> UserData?
- create_user should ensure no duplicate usernames are created.
- Use the UserData dataclass from models/auth_models.py.
"""

import sqlite3
import os
from typing import List, Optional
from datetime import datetime
from models.auth_models import UserData, UserRole


def _get_users_db_connection():
    """Get database connection to users.sqlite"""
    db_path = os.path.join("data", "users.sqlite")
    return sqlite3.connect(db_path)


def read_all_user_data() -> List[UserData]:
    """
    Retrieve all user data from the database.

    Returns:
        List[UserData]: List of all user data objects
    """
    conn = _get_users_db_connection()
    cursor = conn.cursor()

    try:
        cursor.execute(
            "SELECT uuid, username, password_hash, password_salt, role, created_at FROM users"
        )
        rows = cursor.fetchall()

        users = []
        for row in rows:
            user = UserData(
                uuid=row[0],
                username=row[1],
                password_hash=row[2],
                password_salt=row[3],
                role=UserRole(row[4]),
                created_at=datetime.fromisoformat(row[5]) if row[5] else None,
            )
            users.append(user)

        return users
    finally:
        conn.close()


def create_user(user: UserData) -> None:
    """
    Create a new user in the database.

    Args:
        user (UserData): User data object to create

    Raises:
        ValueError: If username already exists
    """
    conn = _get_users_db_connection()
    cursor = conn.cursor()

    try:
        # Check if username already exists
        cursor.execute("SELECT username FROM users WHERE username = ?", (user.username,))
        if cursor.fetchone():
            raise ValueError(f"用户名已存在")

        cursor.execute(
            """
            INSERT INTO users (uuid, username, password_hash, password_salt, role, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
        """,
            (
                user.uuid,
                user.username,
                user.password_hash,
                user.password_salt,
                user.role.value,
                user.created_at.isoformat() if user.created_at else datetime.now().isoformat(),
            ),
        )
        conn.commit()
    finally:
        conn.close()


def remove_user_by_username(username: str) -> None:
    """
    Remove a user from the database by UUID.

    Args:
        user_uuid (str): UUID of the user to remove
    """
    conn = _get_users_db_connection()
    cursor = conn.cursor()
    print(f"Removing user with username: {username}")
    try:
        cursor.execute("DELETE FROM users WHERE username = ?", (username,))
        if cursor.rowcount == 0:
            raise ValueError(f"用户 '{username}' 不存在")
        conn.commit()
    finally:
        conn.close()


def get_user_data_by_username(username: str) -> Optional[UserData]:
    """
    Retrieve user data by username.

    Args:
        username (str): Username to search for

    Returns:
        Optional[UserData]: User data object if found, None otherwise
    """
    conn = _get_users_db_connection()
    cursor = conn.cursor()

    try:
        cursor.execute(
            "SELECT uuid, username, password_hash, password_salt, role, created_at FROM users WHERE username = ?",
            (username,),
        )
        row = cursor.fetchone()

        if row:
            return UserData(
                uuid=row[0],
                username=row[1],
                password_hash=row[2],
                password_salt=row[3],
                role=UserRole(row[4]),
                created_at=datetime.fromisoformat(row[5]) if row[5] else None,
            )

        return None
    finally:
        conn.close()
        
def read_cohort_name_by_id(cohort_id: str) -> Optional[str]:
    """
    Get the name of a cohort by its ID.

    Args:
        cohort_id (str): The unique identifier for the cohort

    Returns:
        Optional[str]: The name of the cohort if found, None otherwise
    """
    db_path = os.path.join("data", "cohorts", f"{cohort_id}.sqlite")
    
    if not os.path.exists(db_path):
        print(f"Cohort database for ID '{cohort_id}' does not exist.")
        return None
    
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()

    try:
        cursor.execute("SELECT name FROM cohorts WHERE id = ?", (cohort_id,))
        row = cursor.fetchone()
        
        if row:
            return row[0]
        
        return None
    finally:
        conn.close()
