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
from models.grades_models import ExamInfo, ScoreType

_main_conn = None

def _get_users_db_connection():
    """Get database connection to users.sqlite"""
    db_path = os.path.join("data", "users.sqlite")
    return sqlite3.connect(db_path)

class DatabaseConnection:
    """Context manager for main database connection"""
    def __init__(self, cohort_id: str):
        self.cohort_id = cohort_id
        self.conn = None
        
    def __enter__(self):
        global _main_conn
        if _main_conn is not None:
            raise RuntimeError("Database connection already open")
        
        db_path = os.path.join("data", "cohorts", f"{self.cohort_id}.sqlite")
        self.conn = sqlite3.connect(db_path)
        _main_conn = self.conn
        return self.conn
        
    def __exit__(self, exc_type, exc_val, exc_tb):
        global _main_conn
        if self.conn:
            self.conn.close()
            _main_conn = None

def open_db(cohort_id: str) -> DatabaseConnection:
    """Open the database connection - returns context manager"""
    return DatabaseConnection(cohort_id)

def close_db() -> None:
    """Close the database connection"""
    global _main_conn
    if _main_conn:
        _main_conn.close()
        _main_conn = None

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
                created_at=datetime.fromisoformat(row[5])
            )
            users.append(user)

        return users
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
                created_at=datetime.fromisoformat(row[5])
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
        
def read_all_exam_info() -> List[ExamInfo]:
    if not _main_conn:
        raise RuntimeError("Database connection is not open")
    
    cursor = _main_conn.cursor()
    try:
        cursor.execute(
            "SELECT id, name, exam_date, grade_level, has_subject_selection, creator, created_at FROM exam_info"
        )
        rows = cursor.fetchall()

        exams = []
        for row in rows:
            exams.append(ExamInfo(
                id=row[0],
                name=row[1],
                exam_date=row[2],
                grade_level=row[3],
                has_subject_selection=row[4],
                creator=row[5],
                created_at=row[6]
            ))

        return exams
    finally:
        cursor.close()
        
def read_exam_info_by_id(exam_id: int) -> ExamInfo:
    if not _main_conn:
        raise RuntimeError("Database connection is not open")
    cursor = _main_conn.cursor()
    try:
        cursor.execute(
            "SELECT id, name, exam_date, grade_level, has_subject_selection, creator, created_at FROM exam_info WHERE id = ?",
            (exam_id,)
        )
        row = cursor.fetchone()

        if row:
            return ExamInfo(
                id=row[0],
                name=row[1],
                exam_date=datetime.fromisoformat(row[2]) if row[2] else None,
                grade_level=row[3],
                has_subject_selection=row[4],
                creator=row[5],
                created_at=row[6]
            )

        raise ValueError(f"找不到考试ID为 {exam_id} 的考试信息")
    
    finally:
        cursor.close()
        
def read_score_types_by_exam_id(exam_id: int) -> List[ScoreType]:
    if not _main_conn:
        raise RuntimeError("Database connection is not open")
    
    cursor = _main_conn.cursor()
    try:
        cursor.execute(
            "SELECT subject_id FROM exam_subjects WHERE exam_id = ?",
            (exam_id,)
        )
        rows = cursor.fetchall()

        return [ScoreType(row[0]) for row in rows]
    
    finally:
        cursor.close()