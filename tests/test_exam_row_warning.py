from datetime import datetime

import pandas as pd

from models.exams_models import ExamInfo
from models.grades_models import Combo, ScoreType
from models.subject_dataclass_helpers import get_subjects_from_combo_and_grade_level, tocol
from services.exams import add_row_warning_flags


def make_exam_info() -> ExamInfo:
    return ExamInfo(
        id=1,
        name="行背景测试",
        exam_date=datetime.now(),
        grade_level=5,
        has_subject_selection=True,
        creator="test",
        subjects_included=get_subjects_from_combo_and_grade_level(Combo.FKB, 5),
    )


def test_marks_absence_and_unknown_combination_rows():
    exam_info = make_exam_info()
    subjects = exam_info.subjects_included or set()
    rows = []
    for combo in [Combo.FKB, Combo.FKB, Combo.NONE]:
        row = {("subject_combination", ""): combo}
        row.update({(tocol(subject), "original_score"): 80 for subject in subjects})
        rows.append(row)
    rows[1][(tocol(ScoreType.MATH), "original_score")] = None
    df = pd.DataFrame(rows)

    add_row_warning_flags(df, exam_info)

    assert df[("_has_row_warning", "")].tolist() == [False, True, True]


def test_does_not_treat_unselected_subjects_as_absences():
    exam_info = make_exam_info()
    subjects = exam_info.subjects_included or set()
    row = {("subject_combination", ""): Combo.FKB}
    row.update({(tocol(subject), "original_score"): 80 for subject in subjects})
    row[(tocol(ScoreType.HISTORY), "original_score")] = None
    df = pd.DataFrame([row])

    add_row_warning_flags(df, exam_info)

    assert df.at[0, ("_has_row_warning", "")] == False
