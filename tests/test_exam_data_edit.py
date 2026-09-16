from datetime import datetime
import sqlite3

import pytest
from fastapi import HTTPException
from pydantic import ValidationError

import database.database_conn as database_conn
import database.database_init as database_init
from api.exams_api import EditExamDataRequest, edit_exam_data_api
from database.database_conn import open_db
from database.database_init import init_cohort_database
from models.exams_models import ExamDataUpdate
from models.grades_models import ScoreType, StatisticType
from services.exams import edit_exam_data


@pytest.fixture
def editable_exam(tmp_path, monkeypatch):
    cohorts_dir = tmp_path / "cohorts"
    monkeypatch.setattr(database_conn, "COHORTS_DATA_DIR", cohorts_dir)
    monkeypatch.setattr(database_init, "COHORTS_DATA_DIR", cohorts_dir)

    cohort_id = "edit-test"
    init_cohort_database(cohort_id, "修改测试")

    with open_db(cohort_id) as conn:
        cursor = conn.cursor()
        now = datetime.now().isoformat()
        cursor.execute(
            "INSERT INTO exam_info "
            "(name, exam_date, grade_level, has_subject_selection, creator, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            ("批量修改测试", "2026-09-16", 4, 0, "tester", now),
        )
        exam_id = cursor.lastrowid
        cursor.executemany(
            "INSERT INTO exam_subjects (exam_id, subject_id) VALUES (?, ?)",
            [
                (exam_id, ScoreType.CHINESE.value),
                (exam_id, ScoreType.MATH.value),
            ],
        )
        cursor.executemany(
            "INSERT INTO student_records "
            "(person_id, class_id, student_number, name, subject_combination, grade_level, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            [
                (1, 1, 1, "学生甲", 0, 4, now),
                (2, 1, 2, "学生乙", 0, 4, now),
            ],
        )
        student_ids = [row[0] for row in cursor.execute("SELECT id FROM student_records ORDER BY id")]
        cursor.executemany(
            "INSERT INTO grade_records (exam_id, student_record_id, subject_id, score) "
            "VALUES (?, ?, ?, ?)",
            [
                (exam_id, student_ids[0], ScoreType.MATH.value, 80),
                # 模拟旧写法产生的重复逻辑记录，修改时应一并清理。
                (exam_id, student_ids[0], ScoreType.MATH.value, 81),
                (exam_id, student_ids[0], ScoreType.CHINESE.value, 90),
                (exam_id, student_ids[1], ScoreType.MATH.value, 70),
            ],
        )
        cursor.execute(
            "INSERT INTO statistic_records "
            "(exam_id, student_id, score_type_id, statistic_type_id, value) VALUES (?, ?, ?, ?, ?)",
            (
                exam_id,
                student_ids[0],
                ScoreType.MATH.value,
                StatisticType.NORMALIZED_SCORE.value,
                85,
            ),
        )
        conn.commit()

    return cohort_id, exam_id, student_ids


def test_batch_edit_is_atomic_and_keeps_latest_cell_value(editable_exam):
    cohort_id, exam_id, student_ids = editable_exam

    updated_count = edit_exam_data(
        cohort_id,
        exam_id,
        [
            ExamDataUpdate(student_record_id=student_ids[0], field="math:original_score", new_value=95),
            ExamDataUpdate(student_record_id=student_ids[0], field="math:original_score", new_value=96),
            ExamDataUpdate(student_record_id=student_ids[1], field="math:original_score", new_value=88),
        ],
    )

    assert updated_count == 2
    with open_db(cohort_id) as conn:
        math_rows = conn.execute(
            "SELECT score FROM grade_records "
            "WHERE exam_id = ? AND student_record_id = ? AND subject_id = ?",
            (exam_id, student_ids[0], ScoreType.MATH.value),
        ).fetchall()
        assert math_rows == [(96,)]
        assert conn.execute(
            "SELECT score FROM grade_records "
            "WHERE exam_id = ? AND student_record_id = ? AND subject_id = ?",
            (exam_id, student_ids[1], ScoreType.MATH.value),
        ).fetchall() == [(88,)]


def test_invalid_item_rejects_entire_batch(editable_exam):
    cohort_id, exam_id, student_ids = editable_exam

    with pytest.raises(ValueError, match="不属于该考试"):
        edit_exam_data(
            cohort_id,
            exam_id,
            [
                ExamDataUpdate(student_record_id=student_ids[0], field="math:original_score", new_value=100),
                ExamDataUpdate(student_record_id=9999, field="math:original_score", new_value=60),
            ],
        )

    with open_db(cohort_id) as conn:
        # 非法项使整批修改失败，合法项也不能被部分保存。
        assert conn.execute(
            "SELECT score FROM grade_records "
            "WHERE exam_id = ? AND student_record_id = ? AND subject_id = ? ORDER BY id",
            (exam_id, student_ids[0], ScoreType.MATH.value),
        ).fetchall() == [(80,), (81,)]


def test_database_error_rolls_back_all_batch_changes(editable_exam):
    cohort_id, exam_id, student_ids = editable_exam
    with open_db(cohort_id) as conn:
        conn.execute(
            "CREATE TRIGGER reject_test_score BEFORE INSERT ON grade_records "
            "WHEN NEW.score = 66 BEGIN SELECT RAISE(ABORT, 'test failure'); END"
        )
        conn.commit()

    with pytest.raises(sqlite3.IntegrityError, match="test failure"):
        edit_exam_data(
            cohort_id,
            exam_id,
            [
                ExamDataUpdate(student_record_id=student_ids[0], field="math:original_score", new_value=100),
                ExamDataUpdate(student_record_id=student_ids[1], field="math:original_score", new_value=66),
            ],
        )

    with open_db(cohort_id) as conn:
        assert conn.execute(
            "SELECT student_record_id, score FROM grade_records "
            "WHERE exam_id = ? AND subject_id = ? ORDER BY student_record_id, id",
            (exam_id, ScoreType.MATH.value),
        ).fetchall() == [
            (student_ids[0], 80),
            (student_ids[0], 81),
            (student_ids[1], 70),
        ]


def test_rejects_non_score_fields_and_out_of_range_values(editable_exam):
    cohort_id, exam_id, student_ids = editable_exam

    with pytest.raises(ValueError, match="不允许修改"):
        edit_exam_data(
            cohort_id,
            exam_id,
            [ExamDataUpdate(student_record_id=student_ids[0], field="math:grade_rank", new_value=1)],
        )

    with pytest.raises(ValidationError):
        ExamDataUpdate(student_record_id=student_ids[0], field="math:original_score", new_value=151)


def test_rejects_subject_not_in_exam(editable_exam):
    cohort_id, exam_id, student_ids = editable_exam

    with pytest.raises(ValueError, match="考试不包含"):
        edit_exam_data(
            cohort_id,
            exam_id,
            [ExamDataUpdate(student_record_id=student_ids[0], field="physics:original_score", new_value=75)],
        )


def test_empty_batch_still_validates_exam(editable_exam):
    cohort_id, _, _ = editable_exam

    with pytest.raises(ValueError, match="考试ID 9999 不存在"):
        edit_exam_data(cohort_id, 9999, [])


def test_api_rejects_mismatched_path_and_body_exam_ids(editable_exam):
    cohort_id, exam_id, _ = editable_exam
    request = EditExamDataRequest(exam_id=exam_id + 1, updates=[])

    with pytest.raises(HTTPException) as exc_info:
        edit_exam_data_api(
            exam_id=exam_id,
            request=request,
            session_id="test-session",
            cohort_id=cohort_id,
        )

    assert exc_info.value.status_code == 400
    assert exc_info.value.detail == "请求路径与请求体中的考试ID不一致"
