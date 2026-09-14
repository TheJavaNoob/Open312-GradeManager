import numpy as np
import pandas as pd

from models.exams_models import ExamInfo, SubsheetType
from models.grades_models import Combo, ScoreType
from models.subject_dataclass_helpers import (
    get_electives_set, 
    get_elective_subjects_from_combo, 
    get_score_tag,
    get_subjects_from_total,
    remove_misc_subjects,
    tocol,
    get_all_score_types_sorted,
    series_or_item
)
from reports.data_formatting import format_class_name, format_combo_string, format_subject_name, format_table_data
from reports.sheet_generation import *

def analyze_data(df, 
                 exam_info: ExamInfo, 
                 subsheets_included:list[SubsheetType]|None = None,
                 drop_internal_data = True) -> dict:
    """
    Side Effects:
        Modifies df to include:
        - Normalized scores for elective subjects (if not provided)
        - Total scores (total3, total4, total6, total9, total7, total_incomplete)
        - Class and grade ranks for each subject and total
        - df is NOT sorted in place, reassign df to ret["main"] to keep sorted DataFrame
        
        Modifies exam_info to include:
        - totals_included: set of ScoreType that includes all total scores calculated
        
        
    Returns:
    A dict of:
    - df: DataFrame with analyzed data
    - df_absence: DataFrame with absence records
    - df_class: DataFrame with class statistics
    - df_segmented: DataFrame with segmented class statistics
    - df_subsheets: (str, DataFrame) with translated subsheet name and subsheet data
    """
    
    # Drop columns where first level starts with "_"
    if drop_internal_data:
        for col in df.columns:
            if isinstance(col, tuple) and col[0].startswith("_"):
                df.drop(columns=[col], inplace=True)
    
    if not exam_info.do_use_original_scores and exam_info.has_subject_selection:
        populate_normalized_scores(df, exam_info)
        
    exam_info.totals_included = populate_all_totals(df, exam_info)
    
    populate_class_grade_ranks(df, exam_info)

    df_absence, df_class, df_segmented, df_subsheets = None, None, None, None

    if subsheets_included is not None:
        df_absence = build_absence_dataframe(df, exam_info)
        
        df_class = build_class_dataframe(df, exam_info)
        
        df_segmented = build_segmented_dataframe(df, exam_info)
    
        df_subsheets = build_subsheet_dataframes(df, subsheets_included, exam_info)
    
    format_table_data(df, exam_info, format_str="gccss")

    df = df.reindex(columns=sorted(df.columns, key=make_column_key))
    
    return {
        "main": df,
        "absence": df_absence,
        "class": df_class,
        "segmented": df_segmented,
        "subsheets": df_subsheets
    }

def analyze_data_for_trend(df, exam_info:ExamInfo):
    
    if not exam_info.do_use_original_scores and exam_info.has_subject_selection:
        populate_normalized_scores(df, exam_info)
        
    exam_info.totals_included = populate_all_totals(df, exam_info)
    
    populate_class_grade_ranks(df, exam_info)

    df = df.reindex(columns=sorted(df.columns, key=make_column_key))
    
    return df
    
def populate_normalized_scores(df, exam_info: ExamInfo):
    subjects_included = exam_info.subjects_included
    if not subjects_included:
        raise ValueError("考试没有包含任何科目，无法计算赋分成绩")
    
    elective_set: set[ScoreType] = get_electives_set()
    
    for subject in subjects_included.intersection(elective_set):
        # Check for existing normalized scores
        if (tocol(subject), "normalized_score") in df.columns:
            continue
        
        if (tocol(subject), "original_score") not in df.columns:
            raise ValueError(f"{format_subject_name(subject)}既没有原始成绩也没有赋分成绩")
        
        # Calculate intermediate row for percentage rank
        percentage_rank = df[(tocol(subject), "original_score")].rank(pct=True)
        
        # Calculate normalized score based on percentage rank using linear interpolation
        df[(tocol(subject), "normalized_score")] = pd.Series(
            percentage_rank,
            index=df.index
        ).apply(
            lambda x: calculate_normalized_score_from_percentage(x)
        )

def calculate_normalized_score_from_percentage(percentage: float):
    if pd.isna(percentage):
        return np.nan

    percentage_cutoffs = [-0.01, 0.02, 0.15, 0.5, 0.85, 1.0] # 5 elements
    grade_cutoffs = [30, 40, 55, 70, 85, 100] # 6 elements

    for i, cutoff in enumerate(percentage_cutoffs):
        if percentage <= cutoff:
            delta_grade = grade_cutoffs[i] - grade_cutoffs[i - 1]
            delta_percentage = percentage_cutoffs[i] - percentage_cutoffs[i - 1]
            # Interpolate between the current and next cutoff
            return round(grade_cutoffs[i] + (percentage - percentage_cutoffs[i]) * delta_grade / delta_percentage)
            
    raise ValueError("成绩数据错误，百分比超出范围: {}".format(percentage))

def populate_all_totals(df, exam_info: ExamInfo):
    """
    Side Effects:
        May add new columns to df for total scores.
        Among columns added: total3, total4, total3_physics, total3_history, total_incomplete, total6, total9, total7
    """
    # Unpack needed info
    assert exam_info.subjects_included is not None, "考试信息中未包含科目列表"
    subjects_included = remove_misc_subjects(exam_info.subjects_included)
    has_subject_selection = exam_info.has_subject_selection
    grade_level = exam_info.grade_level

    score_to_use =  get_score_tag(exam_info)
    
    totals_included = set[ScoreType]()
    
    # populate total3, any NaN subject will result in NaN total3, only original_score is used
    if set([ScoreType.CHINESE, ScoreType.MATH, ScoreType.ENGLISH]).issubset(subjects_included):
        df[("total3", "total_score")] = df[[
            (tocol(ScoreType.CHINESE),"original_score"),
            (tocol(ScoreType.MATH),"original_score"),
            (tocol(ScoreType.ENGLISH),"original_score")
        ]].sum(axis=1, skipna=False)
        totals_included.add(ScoreType.TOTAL3)
    
    # populate total4, only original_score is used
    if has_subject_selection and set([ScoreType.PHYSICS, ScoreType.HISTORY]).issubset(subjects_included):
        for i, row in df.iterrows():
            if row.at[("subject_combination", "")] & (1 << ScoreType.PHYSICS.value):
                df.at[i, ("total4", "total_score")] = row.at[("total3", "total_score")] + row.at[("physics", "original_score")]
            elif row.at[("subject_combination", "")] & (1 << ScoreType.HISTORY.value):
                df.at[i, ("total4", "total_score")] = row.at[("total3", "total_score")] + row.at[("history", "original_score")]

        totals_included.add(ScoreType.TOTAL4)

    # populate total3_physics, only relevant for grade_level >= 4
    if not has_subject_selection and ScoreType.PHYSICS in subjects_included and grade_level >= 4:
        df[("total3_physics", "total_score")] = df[[
            (tocol(ScoreType.CHINESE),"original_score"),
            (tocol(ScoreType.MATH),"original_score"),
            (tocol(ScoreType.ENGLISH),"original_score"),
            (tocol(ScoreType.PHYSICS),"original_score")
        ]].sum(axis=1, skipna=False)
        totals_included.add(ScoreType.TOTAL3_PHYSICS)
        
    # populate total3_history
    if not has_subject_selection and ScoreType.HISTORY in subjects_included and grade_level >= 4:
        df[("total3_history", "total_score")] = df[[
            (tocol(ScoreType.CHINESE),"original_score"),
            (tocol(ScoreType.MATH),"original_score"),
            (tocol(ScoreType.ENGLISH),"original_score"),
            (tocol(ScoreType.HISTORY),"original_score")
        ]].sum(axis=1, skipna=False)
        totals_included.add(ScoreType.TOTAL3_HISTORY)

    # Below populates ONE row of grand total, depending on has_subject_selection and grade_level
    elective_set: set[ScoreType] = get_electives_set()
    set_7_subjects = get_subjects_from_total(ScoreType.TOTAL7)
    set_9_subjects = get_subjects_from_total(ScoreType.TOTAL9)
    
    # A: populate total6, note that it will be saved under original_score regardless the do_use_original_scores flag
    if has_subject_selection and elective_set.issubset(subjects_included):
        for i, row in df.iterrows():
            selected_subjects = get_elective_subjects_from_combo(Combo(row.at[("subject_combination", "")]))
            selected_subjects = [subject for subject in selected_subjects if subject not in {ScoreType.PHYSICS, ScoreType.HISTORY}]
            df.at[i, ("total6", "total_score")] = row.at[("total4", "total_score")] + sum(
                [row.at[(tocol(subject), score_to_use)] for subject in selected_subjects]
            )
        totals_included.add(ScoreType.TOTAL6)
        
    # B: populate total9 (only for exams with no subject selection)
    elif not has_subject_selection and \
        grade_level >= 4 and \
        set_9_subjects.issubset(subjects_included):
        cols_to_sum = [(tocol(scoretype), "original_score") for scoretype in set_9_subjects]
        df[("total9", "total_score")] = df[cols_to_sum].sum(axis=1, skipna=False)
        totals_included.add(ScoreType.TOTAL9)
        
    # C: populate total7 (junior high)
    elif grade_level < 4 and set_7_subjects.issubset(subjects_included):
        cols_to_sum = [(tocol(scoretype), "original_score") for scoretype in set_7_subjects]
        df[("total7", "total_score")] = df[cols_to_sum].sum(axis=1, skipna=False)
        totals_included.add(ScoreType.TOTAL7)
        
    # D: populate total_incomplete
    # "Total" is only calculated if there are more than one subject included
    elif len(subjects_included) > 1:
        if subjects_included == {ScoreType.CHINESE, ScoreType.MATH, ScoreType.ENGLISH}:
            # Total is already calculated as total3
            return totals_included
        elif subjects_included == get_subjects_from_total(ScoreType.TOTAL3_HISTORY) or \
            subjects_included == get_subjects_from_total(ScoreType.TOTAL3_PHYSICS):
            # Total is already calculated as total4 or total3_physics/history
            return totals_included
        cols_to_sum = [(tocol(scoretype), "original_score") for scoretype in subjects_included]
        df[("total_incomplete", "total_score")] = df[cols_to_sum].sum(axis=1, skipna=False)
        totals_included.add(ScoreType.TOTAL_INCOMPLETE)
        
    return totals_included

def populate_class_grade_ranks(df, exam_info: ExamInfo):
    # Unpack needed info
    has_subject_selection = exam_info.has_subject_selection
    grade_level = exam_info.grade_level
    assert exam_info.subjects_included is not None and exam_info.totals_included is not None, "考试信息中未包含科目列表"
    subjects_included = exam_info.subjects_included
    totals_included = exam_info.totals_included
    all_score_types = get_all_score_types_sorted(subjects_included, totals_included, include_misc_subjects=False)
    do_use_original_scores = exam_info.do_use_original_scores
    
    
    # Find all subjects and totals
    for score_type in all_score_types:
        col_to_analyze = (tocol(score_type), get_score_tag(exam_info, score_type))

        if col_to_analyze not in df.columns:
            continue # Just in case, skip if the column doesn't exist
        
        # Calculate grade rank
        if has_subject_selection and score_type in {ScoreType.TOTAL3, ScoreType.TOTAL4, ScoreType.TOTAL6}:
            # 若已选科，总分年级排名文理科分开计算
            phys_mask = df["subject_combination"].apply(lambda x: (x & (1 << ScoreType.PHYSICS.value)) > 0)
            hist_mask = df["subject_combination"].apply(lambda x: (x & (1 << ScoreType.HISTORY.value)) > 0)
            if score_type == ScoreType.TOTAL6:
                # Rank with tie-breaking
                df[("rank_key", "")] = df.apply(make_rank_key, axis=1)

                df.loc[phys_mask, (tocol(score_type), "grade_rank")] = series_or_item(df.loc[phys_mask, ("rank_key", "")].rank(method='min', ascending=False))
                df.loc[hist_mask, (tocol(score_type), "grade_rank")] = series_or_item(df.loc[hist_mask, ("rank_key", "")].rank(method='min', ascending=False))
            
                df.drop(columns=[("rank_key", "")], inplace=True)
            else:
                df.loc[phys_mask, (tocol(score_type), "grade_rank")] = series_or_item(df.loc[phys_mask, col_to_analyze].rank(method='min', ascending=False))
                df.loc[hist_mask, (tocol(score_type), "grade_rank")] = series_or_item(df.loc[hist_mask, col_to_analyze].rank(method='min', ascending=False))
                        
        else:
            df[(tocol(score_type), "grade_rank")] = df[col_to_analyze].rank(method='min', ascending=False)
        
        # Calculate class rank
        for class_id in df["class_id"].unique():
            class_mask = (df["class_id"] == class_id)
            df.loc[class_mask, (tocol(score_type), "class_rank")] = series_or_item(df.loc[class_mask, col_to_analyze].rank(method='min', ascending=False))

def make_rank_key(row):
    """
    * 总分并列按以下优先级依次比较：
        * 语文与数学两科成绩之和‌。
        * 语文或数学单科最高成绩‌。
        * 外语单科成绩‌。
        * 首选科目（物理/历史）单科成绩‌。
        * 再选科目中单科最高成绩‌。
        * 再选科目中单科次高成绩‌。
    """
    row = row.fillna(0)
    total6 = row[("total6", "total_score")]
    chinese = row[("chinese", "original_score")]
    math = row[("math", "original_score")]
    english = row[("english", "original_score")]
    subject_selection = row[("subject_combination", "")]
    if subject_selection == Combo.NONE:
        # 自动推断失败的异常记录不参与六科总分排名。
        return (float("-inf"),) * 7
    if subject_selection & (1 << ScoreType.PHYSICS.value):
        primary_subject = row[("physics", "original_score")]
    else:
        primary_subject = row[("history", "original_score")]
    # Electives (descending highest, then second highest)
    electives = get_elective_subjects_from_combo(Combo(subject_selection))
    electives = [subject for subject in electives if subject not in {ScoreType.PHYSICS, ScoreType.HISTORY}]
    elective_scores = sorted(
        [row[(tocol(subject), "original_score")] if (tocol(subject), "original_score") in row else 0 for subject in electives],
        reverse=True
    )
    elective1 = elective_scores[0]
    elective2 = elective_scores[1]
    
    key = (
        total6,
        (chinese + math),
        max(chinese, math),
        english,
        primary_subject,
        elective1,
        elective2
    )
    
    return key
# Helper functions

def make_column_key(column_index):
    if not isinstance(column_index, tuple):
        raise ValueError("Column index must be a tuple.")
    
    is_subject = not column_index[1] == ""
    
    key1 = 0
    metadata_order = ["student_number", "_student_record_id", "_has_row_warning", "name", "class_id", "subject_combination"]
    score_type_order = [score_type.name.lower() for score_type in ScoreType if score_type.value < ScoreType.ENGLISH_SPEAKING.value]
    
    # insert "english_speaking" after "english"
    score_type_order.insert(score_type_order.index("english") + 1, "english_speaking")
        
    statistic_type_order = ["total_score", "original_score", "normalized_score", "class_rank", "grade_rank", "district_rank", "city_rank"]
    if not is_subject:
        key1 = metadata_order.index(column_index[0])
    else:
        key1 = score_type_order.index(column_index[0])
    
    key2 = statistic_type_order.index(column_index[1]) if column_index[1] else 0
    
    return (is_subject, key1, key2)
