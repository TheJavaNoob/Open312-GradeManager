import pandas as pd

from models.grades_models import Combo
from reports.data_preprocessing import parse_headers


def make_exam_dataframe(subject_counts):
    rows = []
    subjects = ["语文", "数学", "英语", "物理", "历史", "化学", "生物", "政治", "地理"]
    selected = ["语文", "数学", "英语", "物理", "化学", "生物"]
    for index, count in enumerate(subject_counts, start=1):
        row = {"姓名": f"学生{index}", "5位学号": f"501{index:02d}"}
        row.update({subject: None for subject in subjects})
        for subject in selected[:count]:
            row[subject] = 80
        rows.append(row)
    return pd.DataFrame(rows)


def test_infers_combinations_when_six_subjects_are_the_clear_majority():
    df_raw = make_exam_dataframe([6, 6, 6, 6, 6, 6, 6, 6, 5, 4])

    df, _, has_subject_selection, _, _, _, warnings = parse_headers(df_raw)

    assert has_subject_selection is True
    assert all(df.iloc[:8][("subject_combination", "")] == Combo.FKB)
    assert df.iloc[8][("subject_combination", "")] == Combo.NONE
    assert any("不等于六科" in warning and "学生9（5科）" in warning for warning in warnings)


def test_does_not_infer_when_six_subjects_are_not_the_clear_majority():
    df_raw = make_exam_dataframe([6, 6, 6, 6, 6, 6, 6, 5, 5, 5])

    df, _, has_subject_selection, _, _, _, warnings = parse_headers(df_raw)

    assert has_subject_selection is False
    assert ("subject_combination", "") not in df.columns
    assert warnings == []


def test_six_scores_with_an_invalid_elective_pattern_are_warned():
    df_raw = make_exam_dataframe([6] * 10)
    df_raw.loc[9, "英语"] = None
    df_raw.loc[9, "历史"] = 80

    df, _, has_subject_selection, _, _, _, warnings = parse_headers(df_raw)

    assert has_subject_selection is True
    assert df.iloc[9][("subject_combination", "")] == Combo.NONE
    assert any("无法从现有成绩推断" in warning and "学生10" in warning for warning in warnings)


def test_generic_total_rank_is_treated_as_total6_after_inference():
    df_raw = make_exam_dataframe([6] * 10)
    df_raw["总分级排"] = range(1, 11)

    df, _, has_subject_selection, _, _, cols_to_read, _ = parse_headers(df_raw)

    assert has_subject_selection is True
    assert ("total6", "grade_rank") in df.columns
    assert ("total9", "grade_rank") not in df.columns
    assert any(score_type.name == "TOTAL6" for score_type, _ in cols_to_read)
