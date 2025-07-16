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
from models.grades_models import ScoreType, StudentRecord
from models.exams_models import ExamInfo

from database.database_conn import _get_users_db_connection, _get_cohort_db_connection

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
    conn = _get_cohort_db_connection()  # Replace "default" with actual cohort ID
    
    cursor = conn.cursor()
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
    conn = _get_users_db_connection()
    cursor = conn.cursor()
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
    conn = _get_cohort_db_connection()  # Replace "default" with actual cohort ID
    
    cursor = conn.cursor()
    try:
        cursor.execute(
            "SELECT subject_id FROM exam_subjects WHERE exam_id = ?",
            (exam_id,)
        )
        rows = cursor.fetchall()

        return [ScoreType(row[0]) for row in rows]
    
    finally:
        cursor.close()
        
def read_student_records_by_names_as_dict(names: List[str]) -> dict[str, Optional[StudentRecord]]:
    conn = _get_cohort_db_connection()  # Replace "default" with actual cohort ID
    cursor = conn.cursor()

    try:
        # Get latest_record_id from persons table by name, then lookup student_records and join
        # Missing records should be marked as None
        cursor.execute(
            "SELECT sr.id, sr.person_id, sr.class_id, sr.student_number, sr.name, sr.subject_combination, sr.created_at "
            "FROM persons p "
            "LEFT JOIN student_records sr ON p.latest_record_id = sr.id "
            "WHERE p.name IN ({})".format(','.join('?' for _ in names)),
            names
        )
        rows = cursor.fetchall()
        student_records_dict:dict[str, Optional[StudentRecord]] = {name: None for name in names}  # Initialize with None
        
        for row in rows:
            if row is None:
                continue
            
            student_record = StudentRecord(
                id=row[0],
                person_id=row[1],
                class_id=row[2],
                student_number=row[3],
                name=row[4],
                subject_combination=row[5],
                created_at=datetime.fromisoformat(row[6])
            )
            student_records_dict[row[4]] = student_record
            
        return student_records_dict
        
    finally:
        cursor.close()