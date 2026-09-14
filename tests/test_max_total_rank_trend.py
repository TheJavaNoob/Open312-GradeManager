from contextlib import nullcontext
from datetime import datetime

import pandas as pd
import pytest

from models.exams_models import ExamInfo
from models.grades_models import ScoreType, StatisticType
from services import trends


def make_exam(exam_id: int, has_subject_selection: bool, totals: set[ScoreType]) -> ExamInfo:
    return ExamInfo(
        id=exam_id,
        name=f"考试{exam_id}",
        exam_date=datetime(2026, 1, exam_id),
        grade_level=4,
        has_subject_selection=has_subject_selection,
        creator="test",
        subjects_included=set(),
        totals_included=totals,
    )


def make_exam_data(total: ScoreType, grade_rank: int, class_rank: int) -> pd.DataFrame:
    return pd.DataFrame(
        [{
            ("name", ""): "张三",
            (total.name.lower(), "grade_rank"): grade_rank,
            (total.name.lower(), "class_rank"): class_rank,
        }]
    )


def test_max_total_rank_aggregates_six_and_nine_subject_exams(monkeypatch):
    selected_exam = make_exam(1, True, {ScoreType.TOTAL3, ScoreType.TOTAL4, ScoreType.TOTAL6})
    unselected_exam = make_exam(2, False, {ScoreType.TOTAL3, ScoreType.TOTAL9})
    incomplete_exam = make_exam(3, True, {ScoreType.TOTAL3, ScoreType.TOTAL4})

    monkeypatch.setattr(trends, "open_db", lambda _cohort_id: nullcontext())
    monkeypatch.setattr(trends, "populate_exam_data_map", lambda _exam_ids: None)
    monkeypatch.setattr(
        trends,
        "list_exam_data",
        [
            (make_exam_data(ScoreType.TOTAL6, 12, 3), selected_exam),
            (make_exam_data(ScoreType.TOTAL9, 18, 5), unselected_exam),
            (make_exam_data(ScoreType.TOTAL4, 7, 2), incomplete_exam),
        ],
    )

    result = trends.get_trends_data(
        "test",
        ["张三"],
        [1, 2, 3],
        ScoreType.MAX_TOTAL_RANK,
        StatisticType.GRADE_RANK,
    )

    assert result == [{"student_name": "张三", "values": [12, 18, None]}]


def test_max_total_rank_rejects_score_statistics():
    with pytest.raises(ValueError, match="只支持班排或级排"):
        trends.get_trends_data(
            "test",
            ["张三"],
            [1],
            ScoreType.MAX_TOTAL_RANK,
            StatisticType.ORIGINAL_SCORE,
        )
