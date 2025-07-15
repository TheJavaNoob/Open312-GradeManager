import sqlite3
import os
from datetime import datetime
from models.auth_models import UserData

def _get_users_db_connection():
    """
    Get a connection to the users database.
    
    Returns:
        sqlite3.Connection: Connection to the users database
    """
    db_path = os.path.join("data", "users.sqlite")
    return sqlite3.connect(db_path)

def write_new_user(user: UserData) -> None:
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
                user.created_at.isoformat()
            ),
        )
        conn.commit()
    finally:
        conn.close()

def erase_user_by_username(username: str) -> None:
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