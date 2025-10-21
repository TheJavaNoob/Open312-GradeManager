from datetime import datetime
from typing import List
from models.auth_models import SessionData, UserData
from models.grades_models import Person, StatisticType, StudentRecord, ScoreType, Combo, GradeRecord, StatisticRecord
from models.exams_models import ExamInfo

from database.database_conn import _get_cohort_db_connection, _get_users_db_connection

def write_new_user(user: UserData) -> None:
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
        
def write_or_overwrite_session(session: SessionData) -> None:
    conn = _get_users_db_connection()
    cursor = conn.cursor()

    try:
        cursor.execute(
            """
            INSERT OR REPLACE INTO sessions (session_id, user_uuid, username, role, created_at, expires_at, cohort_id)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
            (
                session.session_id,
                session.user_uuid,
                session.username,
                session.role.value,
                session.created_at.isoformat(),
                session.expires_at.isoformat(),
                session.cohort_id if session.cohort_id else None
            ),
        )
        conn.commit()
    finally:
        conn.close()
        
def erase_expired_sessions() -> None:
    conn = _get_users_db_connection()
    cursor = conn.cursor()

    try:
        cursor.execute("DELETE FROM sessions WHERE expires_at < ?", (datetime.now().isoformat(),))
        conn.commit()
    finally:
        conn.close()
        
def erase_session_by_id(session_id: str) -> None:
    conn = _get_users_db_connection()
    cursor = conn.cursor()

    try:
        cursor.execute("DELETE FROM sessions WHERE session_id = ?", (session_id,))

        conn.commit()
    finally:
        conn.close()

def erase_user_by_username(username: str) -> None:
    conn = _get_users_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("DELETE FROM users WHERE username = ?", (username,))
        if cursor.rowcount == 0:
            raise ValueError(f"用户 '{username}' 不存在")
        conn.commit()
    finally:
        conn.close()

def erase_exam_by_id(exam_id: int) -> None:
    conn = _get_cohort_db_connection()
    cursor = conn.cursor()
    
    try:
        # Check if exam exists
        cursor.execute("SELECT id FROM exam_info WHERE id = ?", (exam_id,))
        if not cursor.fetchone():
            raise ValueError(f"考试ID {exam_id} 不存在")
        
        # Delete related records in order (due to foreign key constraints)
        # Delete statistic records
        cursor.execute("DELETE FROM statistic_records WHERE exam_id = ?", (exam_id,))
        
        # Delete grade records
        cursor.execute("DELETE FROM grade_records WHERE exam_id = ?", (exam_id,))
        
        # Delete exam subjects
        cursor.execute("DELETE FROM exam_subjects WHERE exam_id = ?", (exam_id,))
        
        # Delete exam info
        cursor.execute("DELETE FROM exam_info WHERE id = ?", (exam_id,))
        
        conn.commit()
        
    except Exception as e:
        conn.rollback()
        raise e
    finally:
        cursor.close()

def write_exam_info(exam: ExamInfo) -> int:
    """
    Side Effects:
        exam.id is set to the ID of the newly created exam record.
    """
    conn = _get_cohort_db_connection()
    cursor = conn.cursor()
    
    try:
        cursor.execute(
            """
            INSERT INTO exam_info (name, exam_date, grade_level, has_subject_selection, creator, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                exam.name,
                exam.exam_date.isoformat(),
                exam.grade_level,
                exam.has_subject_selection,
                exam.creator,
                exam.created_at.isoformat() if exam.created_at else datetime.now().isoformat()
            )
        )
        conn.commit()
        
        if not cursor.lastrowid:
            raise RuntimeError("考试信息写入失败")
        
        exam.id = cursor.lastrowid
        
        return cursor.lastrowid
    except Exception as e:
        conn.rollback()
        raise e

def write_or_overwrite_person(person: Person) -> int:
    """
    Side Effects:
        person.id is set to the ID of the newly created or updated person record.
    """
    conn = _get_cohort_db_connection()
    cursor = conn.cursor()
    
    try:
        if person.id == 0:
            # If ID is 0, we are inserting a new person
            cursor.execute(
                """
                INSERT OR REPLACE INTO persons (name, latest_record_id)
                VALUES (?, ?)
                """,
                (
                    person.name,
                    person.latest_record_id
                )
            )
        else:
            # If ID is not 0, we are updating an existing person
            cursor.execute(
                """
                UPDATE persons
                SET name = ?, latest_record_id = ?
                WHERE id = ?
                """,
                (
                    person.name,
                    person.latest_record_id,
                    person.id
                )
            )
        conn.commit()
        
        person.id = cursor.lastrowid or person.id
        return person.id
    except Exception as e:
        conn.rollback()
        raise e

def write_student_record(student_record: StudentRecord) -> int:
    """
    Side Effects:
        student_record.id is set to the ID of the newly created student record.
    """
    conn = _get_cohort_db_connection()
    cursor = conn.cursor()
    
    try:
        cursor.execute(
            """
            INSERT INTO student_records (person_id, class_id, student_number, name, subject_combination, grade_level, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                student_record.person_id,
                student_record.class_id,
                student_record.student_number,
                student_record.name,
                student_record.subject_combination.value,
                student_record.grade_level,
                student_record.created_at.isoformat()
            )
        )
        conn.commit()
        
        if not cursor.lastrowid:
            raise RuntimeError("学生记录写入失败")
        
        student_record.id = cursor.lastrowid
        return student_record.id
    except Exception as e:
        conn.rollback()
        raise e

def write_many_grade_records(grade_records: List[GradeRecord]) -> None:
    """
    Side Effects:
        The incoming grade_records will NOT have their IDs set.
    """
    conn = _get_cohort_db_connection()
    cursor = conn.cursor()
    
    try:
        data = [
            (
                record.exam_id,
                record.student_record_id,
                record.subject_id.value,
                str(record.score)
            )
            for record in grade_records
        ]
        
        cursor.executemany(
            """
            INSERT INTO grade_records (exam_id, student_record_id, subject_id, score)
            VALUES (?, ?, ?, ?)
            """,
            data
        )
        conn.commit()
        
    except Exception as e:
        conn.rollback()
        raise e

def write_many_statistics_records(statistics_records: List[StatisticRecord]) -> None:
    """
    Side Effects:
        The incoming grade_records will NOT have their IDs set.
    """
    conn = _get_cohort_db_connection()
    cursor = conn.cursor()
    
    try:
        data = [
            (
                record.exam_id,
                record.student_id,
                record.score_type_id.value,
                record.statistic_type_id.value,
                str(record.value)
            )
            for record in statistics_records
        ]
        
        cursor.executemany(
            """
            INSERT INTO statistic_records (exam_id, student_id, score_type_id, statistic_type_id, value)
            VALUES (?, ?, ?, ?, ?)
            """,
            data
        )
        conn.commit()
        
    except Exception as e:
        conn.rollback()
        raise e

def write_subjects_in_exam(exam_id: int, subjects_included: set[ScoreType]) -> None:
    conn = _get_cohort_db_connection()
    
    cursor = conn.cursor()
    
    try:
        data = [
            (exam_id, subject.value)
            for subject in subjects_included
        ]
        
        cursor.executemany(
            """
            INSERT INTO exam_subjects (exam_id, subject_id)
            VALUES (?, ?)
            """,
            data
        )
        conn.commit()
        
    except Exception as e:
        conn.rollback()
        raise e
    
def write_classes_table(classes_included: set[int]) -> None:
    conn = _get_cohort_db_connection()
    if conn is None:
        raise RuntimeError("数据库连接未初始化")
    
    cursor = conn.cursor()
    
    try:
        
        data = [(id, f"{id}班") for id in classes_included]
        cursor.executemany(
            "INSERT OR REPLACE INTO classes (id, name) VALUES (?, ?)",
            data
        )
        
        conn.commit()
        
    except Exception as e:
        conn.rollback()
        raise e

def debug_erase_everything():
    conn = _get_cohort_db_connection()
    if conn is None:
        raise RuntimeError("数据库连接未初始化")
    
    cursor = conn.cursor()
    
    try:
        cursor.execute("DELETE FROM exam_info")
        cursor.execute("DELETE FROM exam_subjects")
        cursor.execute("DELETE FROM grade_records")
        cursor.execute("DELETE FROM student_records")
        cursor.execute("DELETE FROM statistic_records")
        cursor.execute("DELETE FROM persons")
        cursor.execute("DELETE FROM classes")
        cursor.execute("DELETE FROM sqlite_sequence")  # Reset auto-increment IDs
        conn.commit()
        
    except Exception as e:
        conn.rollback()
        raise e
    finally:
        cursor.close()
        
def write_or_overwrite_exam_data(exam_id:int, student_record_id:int, score_type_id: int, statistic_type_id: int, value: float) -> None:
    conn = _get_cohort_db_connection()
    cursor = conn.cursor()
    
    try:
        if statistic_type_id == StatisticType.ORIGINAL_SCORE:
            # For original scores, we update the grade_records table
            cursor.execute(
                """
                INSERT OR REPLACE INTO grade_records (exam_id, student_record_id, subject_id, score)
                VALUES (?, ?, ?, ?)
                """,
                (exam_id, student_record_id, score_type_id, value)
            )
        else:
            # For other statistic types, we update the statistic_records table
            cursor.execute(
                """
                INSERT OR REPLACE INTO statistic_records (exam_id, student_id, score_type_id, statistic_type_id, value)
                VALUES (?, ?, ?, ?, ?)
                """,
                (exam_id, student_record_id, score_type_id, statistic_type_id, value)
            )
        conn.commit()
        
    except Exception as e:
        conn.rollback()
        raise e
    finally:
        cursor.close()