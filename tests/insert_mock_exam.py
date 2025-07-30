"""
Script to insert mock exam data into a cohort database for testing purposes.
Usage: python scripts/insert_mock_exam.py [cohort_id]
"""

import sqlite3
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from models.grades_models import Combo, ScoreType
from models.exams_models import ExamInfo
from models.subject_dataclass_helpers import get_subjects_from_total

def insert_mock_exam_data(cohort_id: str = "2025g"):
    """Insert mock exam data into the specified cohort database."""
    
    DATA_DIR = os.getenv("OPEN312_DATA_DIR", "data/")
    db_path = os.path.join(DATA_DIR, f"cohorts/{cohort_id}.sqlite")
    
    # Check if database exists
    if not os.path.exists(db_path):
        raise FileNotFoundError(f"Cohort database for ID '{cohort_id}' does not exist")
        return False
    
    # Connect to database
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    # Remove everything in exam_info and exam_subjects tables
    cursor.execute("DELETE FROM exam_info")
    cursor.execute("DELETE FROM exam_subjects")
    
    try:
        # Insert mock exam info
        mock_exams: list[ExamInfo] = [
            ExamInfo(
                id=0,
                name="2025届高三模拟考试",
                exam_date=datetime(2025, 5, 20),
                grade_level=6,
                has_subject_selection=True,
                creator="admin"
            ),
            ExamInfo(
                id=0,
                name="2025届高二模拟考试",
                exam_date=datetime(2025, 4, 15),
                grade_level=5,
                has_subject_selection=True,
                creator="admin"
            )
        ]
        
        inserted_exam_ids = []
        
        for exam in mock_exams:
            cursor.execute("""
                INSERT INTO exam_info (name, exam_date, grade_level, has_subject_selection, creator, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (
                exam.name,
                exam.exam_date.isoformat() if exam.exam_date else None,
                exam.grade_level,
                exam.has_subject_selection,
                exam.creator,
                datetime.now().isoformat()
            ))
            
            exam_id = cursor.lastrowid
            inserted_exam_ids.append(exam_id)
            print(f"插入考试：{exam.name} (ID: {exam_id})")
        
        # Insert exam subjects for each exam
        # Subject IDs: 1=语文, 2=数学, 3=英语, 4=物理, 5=历史, 6=化学, 7=生物, 8=政治, 9=地理
        
        for i, exam_id in enumerate(inserted_exam_ids):
            if mock_exams[i].has_subject_selection:
                # High school exams with subject selection (3+1+2 model)
                subjects = get_subjects_from_total(ScoreType.TOTAL9, Combo.NONE)
            else:
                # Junior high exams - core subjects only
                subjects = get_subjects_from_total(ScoreType.TOTAL7, Combo.NONE)
            
            for subject_id in subjects:
                cursor.execute("""
                    INSERT INTO exam_subjects (exam_id, subject_id)
                    VALUES (?, ?)
                """, (exam_id, subject_id))
            
            print(f"为考试 {exam_id} 添加了 {len(subjects)} 个科目")
        
        # Commit changes
        conn.commit()
        print(f"成功插入 {len(mock_exams)} 个模拟考试数据")
        return True
        
    except sqlite3.Error as e:
        print(f"数据库错误：{e}")
        conn.rollback()
        return False
    
    finally:
        conn.close()

if __name__ == "__main__":
    cohort_id = sys.argv[1] if len(sys.argv) > 1 else "2025g"
    
    print(f"正在为届别 {cohort_id} 插入模拟考试数据...")
    
    # Create scripts directory if it doesn't exist
    os.makedirs("scripts", exist_ok=True)
    
    success = insert_mock_exam_data(cohort_id)
    
    if success:
        print("模拟数据插入完成！")
    else:
        print("模拟数据插入失败！")
        sys.exit(1)
