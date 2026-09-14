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
import pandas as pd
from typing import List, Optional
from datetime import datetime
import numpy as np

from models.auth_models import SessionData, UserData, UserRole
from models.grades_models import Class, Combo, GradeRecord, ScoreType, StatisticRecord, StatisticType, StudentRecord
from models.exams_models import ExamInfo
from models.subject_dataclass_helpers import tocol

from database.database_conn import _get_users_db_connection, _get_cohort_db_connection
from services.directories import COHORTS_DATA_DIR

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
        
def read_all_sessions() -> List[SessionData]:
    """
    Retrieve all session data from the database.

    Returns:
        List[SessionData]: List of all session data objects
    """
    conn = _get_users_db_connection()
    cursor = conn.cursor()

    try:
        cursor.execute(
            "SELECT session_id, user_uuid, username, role, created_at, expires_at, cohort_id FROM sessions"
        )
        rows = cursor.fetchall()

        sessions = []
        for row in rows:
            session = SessionData(
                session_id=row[0],
                user_uuid=row[1],
                username=row[2],
                role=UserRole(row[3]),
                created_at=datetime.fromisoformat(row[4]),
                expires_at=datetime.fromisoformat(row[5]),
                cohort_id=row[6] if row[6] else None
            )
            sessions.append(session)

        return sessions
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
    db_path = COHORTS_DATA_DIR / f"{cohort_id}.sqlite"

    if not db_path.exists():
        raise FileNotFoundError(f"届次 '{cohort_id}' 不存在")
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
    conn = _get_cohort_db_connection()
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
                exam_date=datetime.fromisoformat(row[2]),
                grade_level=row[3],
                has_subject_selection=row[4],
                creator=row[5],
                created_at=row[6]
            )

        raise FileNotFoundError(f"找不到考试ID为 {exam_id} 的考试信息")
    
    finally:
        cursor.close()
        
def read_score_types_by_exam_id(exam_id: int) -> set[ScoreType]:
    conn = _get_cohort_db_connection()  # Replace "default" with actual cohort ID
    
    cursor = conn.cursor()
    try:
        cursor.execute(
            "SELECT subject_id FROM exam_subjects WHERE exam_id = ?",
            (exam_id,)
        )
        rows = cursor.fetchall()

        return {ScoreType(row[0]) for row in rows}
    
    finally:
        cursor.close()
        
def read_student_records_by_names_as_dict(names: List[str]) -> dict[str, Optional[StudentRecord]]:
    conn = _get_cohort_db_connection()  # Replace "default" with actual cohort ID
    cursor = conn.cursor()
    
    try:
        # Get latest_record_id from persons table by name, then lookup student_records and join
        # Missing records should be marked as None
        cursor.execute(
            "SELECT sr.id, sr.person_id, sr.class_id, sr.student_number, sr.name, sr.subject_combination, sr.grade_level, sr.created_at "
            "FROM persons p "
            "LEFT JOIN student_records sr ON p.latest_record_id = sr.id "
            "WHERE p.name IN ({})".format(','.join('?' for _ in names)),
            names
        )
        rows = cursor.fetchall()
        student_records_dict:dict[str, Optional[StudentRecord]] = {name: None for name in names}  # Initialize with None
        
        for row in rows:

            if row is None or row[4] is None:
                continue

            student_record = StudentRecord(
                id=row[0],
                person_id=row[1],
                class_id=row[2],
                student_number=row[3],
                name=row[4],
                subject_combination=row[5],
                grade_level=row[6],
                created_at=datetime.fromisoformat(row[7])
            )
            student_records_dict[row[4]] = student_record
            
        return student_records_dict
        
    finally:
        cursor.close()
        
def read_all_students() -> List[StudentRecord]:
    conn = _get_cohort_db_connection()
    cursor = conn.cursor()
    
    try:
        cursor.execute(
            "SELECT sr.id, sr.person_id, sr.class_id, sr.student_number, sr.name, sr.subject_combination, sr.grade_level, sr.created_at "
            "FROM persons p "
            "LEFT JOIN student_records sr ON p.latest_record_id = sr.id"
        )
        rows = cursor.fetchall()
        
        students = []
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
                grade_level=row[6],
                created_at=datetime.fromisoformat(row[7])
            )
            students.append(student_record)
            
        return students
        
    finally:
        cursor.close()
        
def read_all_classes() -> List[Class]:
    conn = _get_cohort_db_connection()
    
    cursor = conn.cursor()

    try:
        cursor.execute(
            "SELECT id, name FROM classes"
        )
        rows = cursor.fetchall()

        classes_list = [Class(id=row[0], name=row[1]) for row in rows]
        classes_list.sort(key=lambda c: c.id)  # Sort by ID for consistency
        
        return classes_list
    
    finally:
        cursor.close()
    
def read_exam_data_by_id(exam_id: int):
    """
    Read exam data by exam ID and return a DataFrame with student records and their scores.
    
    Returns:
    - df: pd.DataFrame with columns: 
    student_name, student_record_id, class_id, student_number, subject_combination, and each subject in subjects_included
    - exam_info: ExamInfo object with exam details
    - subjects_included: List of ScoreType objects representing subjects included in the exam
    """
    conn = _get_cohort_db_connection()
    cursor = conn.cursor()

    try:
        exam_info = read_exam_info_by_id(exam_id)

        # Read subjects included in the exam
        cursor.execute(
            "SELECT subject_id FROM exam_subjects WHERE exam_id = ?",
            (exam_id,)
        )
        subjects_included = [ScoreType(row[0]) for row in cursor.fetchall()]
        subjects_included.sort(key=lambda s: s.value)  # Sort subjects by value for consistency
        
        # Read all grade records for the exam
        cursor.execute(
            "SELECT id, student_record_id, subject_id, score FROM grade_records WHERE exam_id = ?",
            (exam_id,)
        )
        grade_records = cursor.fetchall() # type is List[Tuple[int, ScoreType, Decimal]]
        
        
        # Create grade record mapping
        grade_record_map = {}
        for id, student_record_id, subject_id, score in grade_records:
            grade_record = GradeRecord(
                id=id,
                exam_id=exam_id,
                student_record_id=student_record_id,
                subject_id=ScoreType(subject_id),
                score=score
            )
            
            if student_record_id not in grade_record_map:
                grade_record_map[student_record_id] = []
            grade_record_map[student_record_id].append(grade_record)

        # Read statistic records for the exam
        cursor.execute(
            "SELECT id, exam_id, student_id, score_type_id, statistic_type_id, value FROM statistic_records WHERE exam_id = ?",
            (exam_id,)
        )
        statistic_records = cursor.fetchall()
        statistic_record_map = {}
        for id, exam_id, student_id, score_type_id, statistic_type_id, value in statistic_records:
            statistic_record = StatisticRecord(
                id=id,
                exam_id=exam_id,
                student_id=student_id,
                score_type_id=ScoreType(score_type_id),
                statistic_type_id=StatisticType(statistic_type_id),
                value=value
            )
            if student_id not in statistic_record_map:
                statistic_record_map[student_id] = []
            statistic_record_map[student_id].append(statistic_record)

        # 赋分存储在统计记录中；没有原始分时也必须能读取到对应学生。
        student_record_ids = set(grade_record_map) | set(statistic_record_map)

        student_records_list = []
        if student_record_ids:
            cursor.execute(
                "SELECT id, person_id, class_id, student_number, name, subject_combination, grade_level, created_at FROM student_records WHERE id IN ({})".format(
                    ','.join('?' for _ in student_record_ids)
                ),
                tuple(student_record_ids)
            )
            for row in cursor.fetchall():
                student_records_list.append(StudentRecord(
                    id=row[0],
                    person_id=row[1],
                    class_id=row[2],
                    student_number=row[3],
                    name=row[4],
                    subject_combination=Combo(row[5]),
                    grade_level=row[6],
                    created_at=datetime.fromisoformat(row[7])
                ))

        # Sort student records by class_id and student_number
        student_records_list.sort(key=lambda s: (s.class_id, s.student_number))

        # Initialize DataFrame columns
        df_data = []

        # Populate DataFrame with student records and their scores
        for student_record in student_records_list:   
            row_data = {
                ("name", ""): student_record.name,
                ("_student_record_id", ""): student_record.id,
                ("class_id", ""): student_record.class_id,
                ("student_number", ""): student_record.student_number,
                ("subject_combination", ""): student_record.subject_combination,
                # 即使只导入了赋分，也保留可见且可编辑的原始分空列。
                **{
                    (tocol(subject), "original_score"): np.nan
                    for subject in subjects_included
                },
                **{
                    (tocol(ScoreType(grade_record.subject_id)), "original_score"): float(grade_record.score)
                    for grade_record in grade_record_map.get(student_record.id, [])
                },
                **{
                    (tocol(ScoreType(statistic.score_type_id)), tocol(StatisticType(statistic.statistic_type_id))): float(statistic.value)
                     for statistic in statistic_record_map.get(student_record.id, [])
                }
            }
            if not exam_info.has_subject_selection:
                row_data.pop(("subject_combination", ""), None)
            
            df_data.append(row_data)

        df = pd.DataFrame(df_data)
        
        df.columns = pd.MultiIndex.from_tuples(df.columns) # type: ignore
        
        # Populate exam info
        exam_info.subjects_included = set(subjects_included)

        return df, exam_info
    finally:
        cursor.close()


"""
Read all grade and statistic records for a specific student by person ID and exam IDs.
"""
def read_exam_data_by_student(person_id, exam_ids:list[int]):
    """
    Returns:
    - df: pd.DataFrame 
    - exam_info_list: List of ExamInfo objects for the exams
    - student_record: StudentRecord object for the student
    """
    conn = _get_cohort_db_connection()
    cursor = conn.cursor()

    try:
        # Read student records by person ID
        cursor.execute(
            "SELECT id, person_id, class_id, student_number, name, subject_combination, grade_level, created_at FROM student_records WHERE person_id = ?",
            (person_id,)
        )
        result = cursor.fetchone()
        
        if not result:
            raise ValueError(f"找不到与person_id {person_id} 关联的学生记录")
        
        student_record = StudentRecord(
            id=result[0],
            person_id=result[1],
            class_id=result[2],
            student_number=result[3],
            name=result[4],
            subject_combination=Combo(result[5]),
            grade_level=result[6],
            created_at=datetime.fromisoformat(result[7])
        )
        
        # Read exam info for the given exam IDs
        cursor.execute(
            "SELECT id, name, exam_date, grade_level, has_subject_selection, creator, created_at FROM exam_info WHERE id IN ({})".format(
                ','.join('?' for _ in exam_ids)
            ),
            exam_ids
        )
        exam_info_rows = cursor.fetchall()
        if not exam_info_rows:
            raise ValueError(f"找不到与exam_ids {exam_ids} 关联的考试信息")
        exam_info_list = []
        subjects_included = set()  # To collect all subjects across exams
        
        for row in exam_info_rows:
            exam_info_list.append(ExamInfo(
                id=row[0],
                name=row[1],
                exam_date=datetime.fromisoformat(row[2]),
                grade_level=row[3],
                has_subject_selection=row[4],
                creator=row[5],
                created_at=row[6],
                subjects_included=read_score_types_by_exam_id(row[0])
            ))
            subjects_included.update(read_score_types_by_exam_id(row[0]))

        exam_info_list.sort(key=lambda e: e.exam_date if e.exam_date else datetime.min)
        
        # Read all grade records for the exams
        cursor.execute("""
            SELECT id, exam_id, student_record_id, subject_id, score FROM grade_records 
            WHERE student_record_id = ? AND exam_id IN ({})
            """.format(','.join('?' for _ in exam_ids)),
            (student_record.id, *exam_ids)
        )
        grade_records = cursor.fetchall()  
        
        # Create grade record mapping
        grade_record_map = {}
        for id, exam_id, student_record_id, subject_id, score in grade_records:
            grade_record = GradeRecord(
                id=id,
                exam_id=exam_id,
                student_record_id=student_record_id,
                subject_id=ScoreType(subject_id),
                score=score
            )
            
            if exam_id not in grade_record_map:
                grade_record_map[exam_id] = []
            grade_record_map[exam_id].append(grade_record)
            
        # Build DataFrame with each row being a subject

        df = pd.DataFrame(
                columns=[exam.id for exam in exam_info_list],
                index=[tocol(subject) for subject in subjects_included]
            )
        
        for exam_info in exam_info_list:
            exam_info:ExamInfo
            if not exam_info.subjects_included:
                continue # Should not happen, but just in case
            
            for subject in exam_info.subjects_included:
                subject_name = tocol(subject)
                grade_record:GradeRecord|None = grade_record_map.get(exam_info.id, None)
                if not grade_record:
                    df.at[subject_name, exam_info.id] = np.nan
                else:
                    df.at[subject_name, exam_info.id] = float(grade_record.score)
        
        # Drop empty rows
        df = df.dropna(how='all', axis=0)  # Drop rows where all values are NaN

        return df, exam_info_list, student_record
    
    finally:
        cursor.close()
        
