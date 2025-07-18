import stat
import numpy as np
import pandas as pd
from functools import cmp_to_key

from models.exams_models import ExamInfo
from models.grades_models import Combo, ScoreType
from models.subject_dataclass_helpers import get_elective_subjects_from_combo, get_subjects_from_combo_and_grade_level, tocol
from reports.data_formatting import format_class_name, format_combo_string, format_subject_name

def analyze_data(df, exam_info: ExamInfo, subjects_included: set[ScoreType], do_use_original_scores=False):
    """
    Side Effects:
        Modifies df to include:
        - Normalized scores for elective subjects (if not provided)
        - Total scores (total3, total4, total6, total9, total7, total_incomplete)
        - Class and grade ranks for each subject and total
    Returns:
    - df: DataFrame with analyzed data
    - df_absence: DataFrame with absence records
    - df_class: DataFrame with class statistics
    - df_segmented: DataFrame with segmented class statistics
    """
    
    has_subject_selection = exam_info.has_subject_selection
    grade_level = exam_info.grade_level

    if not do_use_original_scores:
        populate_normalized_scores(df, subjects_included)
        
    totals_included = populate_all_totals(df, has_subject_selection, subjects_included, grade_level, do_use_original_scores)

    all_score_types = get_all_score_types(subjects_included, totals_included)
    
    df_absence = find_absence_records(df, subjects_included, has_subject_selection, grade_level)

    populate_class_grade_ranks(df, all_score_types, do_use_original_scores, has_subject_selection)

    # return df, df_absence, df, df

    df_class = generate_class_statistics(df, all_score_types, do_use_original_scores)
    
    df_segmented = generate_segemented_class_statistics(df, subjects_included, do_use_original_scores)

    format_table_data(df, grade_level, format_str="gccss", has_subject_selection=has_subject_selection)

    df = df.reindex(columns=sorted(df.columns, key=make_column_key))
    
    return df, df_absence, df_class, df_segmented
    
def populate_normalized_scores(df, subjects_included: set[ScoreType]):
    elective_set: set[ScoreType] = set([ScoreType.CHEMISTRY, ScoreType.BIOLOGY, ScoreType.POLITICS, ScoreType.GEOGRAPHY])
    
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
        
def get_all_score_types(subjects_included: set[ScoreType], totals_included: set[ScoreType], include_misc_subjects=False) -> list[ScoreType]:
    if not include_misc_subjects:
        # Remove English Speaking
        subjects_included.discard(ScoreType.ENGLISH_SPEAKING)

    # Sort high to low
    return sorted(subjects_included.union(totals_included), key=lambda x: x.value, reverse=True)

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

def populate_all_totals(df, has_subject_selection, subjects_included, grade_level, do_use_original_scores):
    """
    Side Effects:
        May add new columns to df for total scores.
        Among columns added: total3, total4, total3_physics, total3_history, total_incomplete, total6, total9, total7
    """
    totals_included = set[ScoreType]()
    score_to_use =  "original_score" if do_use_original_scores else "normalized_score"
    
    subjects_included.discard(ScoreType.ENGLISH_SPEAKING)  # Remove English Speaking if present
    
    # populate total3, any NaN subject will result in NaN total3
    if set([ScoreType.CHINESE, ScoreType.MATH, ScoreType.ENGLISH]).issubset(subjects_included):
        df[("total3", "total_score")] = df[[
            (tocol(ScoreType.CHINESE),"original_score"),
            (tocol(ScoreType.MATH),"original_score"),
            (tocol(ScoreType.ENGLISH),"original_score")
        ]].sum(axis=1, skipna=False)
        totals_included.add(ScoreType.TOTAL3)
    
    # populate total4
    if has_subject_selection and set([ScoreType.PHYSICS, ScoreType.HISTORY]).issubset(subjects_included):
        for i, row in df.iterrows():
            if row.at[("subject_combination", "")] & (1 << ScoreType.PHYSICS.value):
                df.at[i, ("total4", "total_score")] = row.at[("total3", "total_score")] + row.at[("physics", "original_score")]
            elif row.at[("subject_combination", "")] & (1 << ScoreType.HISTORY.value):
                df.at[i, ("total4", "total_score")] = row.at[("total3", "total_score")] + row.at[("history", "original_score")]

        totals_included.add(ScoreType.TOTAL4)

    # populate total3_physics
    if not has_subject_selection and ScoreType.PHYSICS in subjects_included:
        df[("total3_physics", "total_score")] = df[[
            (tocol(ScoreType.CHINESE),"original_score"),
            (tocol(ScoreType.MATH),"original_score"),
            (tocol(ScoreType.ENGLISH),"original_score"),
            (tocol(ScoreType.PHYSICS),"original_score")
        ]].sum(axis=1, skipna=False)
        totals_included.add(ScoreType.TOTAL3_PHYSICS)
        
    # populate total3_history
    if not has_subject_selection and ScoreType.HISTORY in subjects_included:
        df[("total3_history", "total_score")] = df[[
            (tocol(ScoreType.CHINESE),"original_score"),
            (tocol(ScoreType.MATH),"original_score"),
            (tocol(ScoreType.ENGLISH),"original_score"),
            (tocol(ScoreType.HISTORY),"original_score")
        ]].sum(axis=1, skipna=False)
        totals_included.add(ScoreType.TOTAL3_HISTORY)

    # Below populates ONE row of total, depending on has_subject_selection and grade_level
    elective_set: set[ScoreType] = set([ScoreType.CHEMISTRY, ScoreType.BIOLOGY, ScoreType.POLITICS, ScoreType.GEOGRAPHY])  
    set_7_subjects = set([ScoreType.CHINESE, ScoreType.MATH, ScoreType.ENGLISH, ScoreType.PHYSICS, ScoreType.CHEMISTRY, ScoreType.POLITICS, ScoreType.HISTORY])
    
    # populate total6, note that it will be saved under original_score regardless the do_use_original_scores flag
    if has_subject_selection and elective_set.issubset(subjects_included):
        for i, row in df.iterrows():
            selected_subjects = get_elective_subjects_from_combo(Combo(row.at[("subject_combination", "")]))
            selected_subjects = [subject for subject in selected_subjects if subject not in {ScoreType.PHYSICS, ScoreType.HISTORY}]
            df.at[i, ("total6", "total_score")] = row.at[("total4", "total_score")] + sum(
                [row.at[(tocol(subject), score_to_use)] for subject in selected_subjects]
            )
        totals_included.add(ScoreType.TOTAL6)
        
    # populate total9 (only for exams with no subject selection)
    elif not has_subject_selection and grade_level >= 4 and set([scoretype for scoretype in ScoreType if scoretype.value < 10]).issubset(subjects_included):
        cols_to_sum = [(tocol(scoretype), "original_score") for scoretype in ScoreType if scoretype.value < 10]
        df[("total9", "total_score")] = df[cols_to_sum].sum(axis=1, skipna=False)
        totals_included.add(ScoreType.TOTAL9)
        
    # populate total7 (junior high)
    elif grade_level < 4 and set_7_subjects.issubset(subjects_included):
        df[("total7", "total_score")] = df[[(tocol(subject), "original_score") for subject in set_7_subjects]].sum(axis=1, skipna=False)
        totals_included.add(ScoreType.TOTAL7)
        
    # populate total_incomplete
    else:
        if subjects_included == {ScoreType.CHINESE, ScoreType.MATH, ScoreType.ENGLISH}:
            # Total is already calculated as total3
            return totals_included
        elif subjects_included == {ScoreType.CHINESE, ScoreType.MATH, ScoreType.ENGLISH, ScoreType.PHYSICS} or \
            subjects_included == {ScoreType.CHINESE, ScoreType.MATH, ScoreType.ENGLISH, ScoreType.HISTORY}:
            # Total is already calculated as total4 or total3_physics/history
            return totals_included
        cols_to_sum = [(tocol(scoretype), "original_score") for scoretype in subjects_included]
        df[("total_incomplete", "total_score")] = df[cols_to_sum].sum(axis=1, skipna=False)
        totals_included.add(ScoreType.TOTAL_INCOMPLETE)
        
    return totals_included


def find_absence_records(df, subjects_included, has_subject_selection, grade_level):
    df_absence = pd.DataFrame(columns=["name", "student_number", "class_id", "absence_subjects"])
    absence_data = []
    for i, row in df.iterrows():
        absent_subjects = []
        if has_subject_selection:
            subjects_expected = set(get_subjects_from_combo_and_grade_level(row.at[("subject_combination", "")], grade_level)).intersection(subjects_included)
        else:
            subjects_expected = subjects_included
        for subject in subjects_expected:
            has_original_score = (tocol(subject), "original_score") in df.columns and not pd.isna(row.at[(tocol(subject), "original_score")])
            has_normalized_score = (tocol(subject), "normalized_score") in df.columns and not pd.isna(row.at[(tocol(subject), "normalized_score")])
            if not has_original_score and not has_normalized_score:
                absent_subjects.append(format_subject_name(subject))

        if absent_subjects:
            absence_data.append({
                "name": row.at[("name", "")],
                "student_number": row.at[("student_number", "")],
                "class_id": row.at[("class_id", "")],
                "absence_subjects": ", ".join(absent_subjects)
            })
    
    df_absence = pd.concat([df_absence, pd.DataFrame(absence_data)], ignore_index=True)
    return df_absence

def populate_class_grade_ranks(df, all_score_types, do_use_original_scores, has_subject_selection=False):
    # Find all subjects and totals
    for score_type in all_score_types:
        col_to_analyze = (tocol(score_type), get_score_tag(score_type, do_use_original_scores))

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

def get_score_tag(score_type: ScoreType, do_use_original_scores: bool) -> str:
    if ScoreType.TOTAL3 <= score_type <= ScoreType.TOTAL_INCOMPLETE:
        return "total_score"
    
    if do_use_original_scores:
        return "original_score"
    
    if score_type in {ScoreType.CHEMISTRY, ScoreType.BIOLOGY, ScoreType.POLITICS, ScoreType.GEOGRAPHY}:
        return "normalized_score"

    return "original_score"

def generate_class_statistics(df, all_score_types, do_use_original_scores):
    """
    Returns:
        df with class statistics added.
        Rows: multi-index (score_type, class_id) with class_id=0 representing overall statistics.
        Columns: count, mean, median, std, min, max
    """
    all_classes_plus_0 = list(df["class_id"].unique()) + [0]  # Add 0 for overall statistics
    all_classes_plus_0 = sorted(all_classes_plus_0)  # Sort classes for consistent order
    score_types_str = [tocol(score_type) for score_type in all_score_types]
    index = pd.MultiIndex.from_product(
            [score_types_str, all_classes_plus_0],
            names=["score_type", "class_id"]
        )
    df_class = pd.DataFrame(columns=[
        "count", "mean", "median", "std", "min", "max", "grade_class_rank", "top_20p", "bottom_20p", "top_20p_percent", "bottom_20p_percent"
    ], index=index)
    
    # Ensure NO multi-index in columns
    df_class.columns = pd.Index(df_class.columns, name="statistics")

    for score_type in all_score_types:
        col_to_analyze = (tocol(score_type), get_score_tag(score_type, do_use_original_scores))
        
        score_type = tocol(score_type)  # Convert ScoreType to string for index
        for class_id in all_classes_plus_0:
            if class_id == 0:
                class_mask = df["class_id"].notna()
            else:
                class_mask = (df["class_id"] == class_id)
            
            masked_col = df.loc[class_mask, col_to_analyze]
            # 跳过全空数据（可能因为某班不选某科）
            if masked_col.empty or masked_col.isna().all():
                if (score_type, class_id) in df_class.index:
                    df_class.drop((score_type, class_id), inplace=True)
                continue
            
            stats = masked_col.describe()
            df_class.at[(score_type, class_id), "count"] = stats["count"]
            df_class.at[(score_type, class_id), "mean"] = stats["mean"].round(2)
            df_class.at[(score_type, class_id), "median"] = stats["50%"].round(2)
            df_class.at[(score_type, class_id), "std"] = stats["std"].round(2)
            df_class.at[(score_type, class_id), "min"] = stats["min"]
            df_class.at[(score_type, class_id), "max"] = stats["max"]
            
            
            # Top and bottom 20%
            if stats["count"] > 0 and class_id != 0:
                # calculate top 20% and bottom 20%
                mark_80p = masked_col.quantile(0.8)
                mark_20p = masked_col.quantile(0.2)
                df_class.at[(score_type, class_id), "top_20p"] = masked_col[masked_col > mark_80p].count()
                df_class.at[(score_type, class_id), "bottom_20p"] = masked_col[masked_col < mark_20p].count()
                df_class.at[(score_type, class_id), "top_20p_percent"] = round(df_class.at[(score_type, class_id), "top_20p"] / stats["count"] * 100, 2)
                df_class.at[(score_type, class_id), "bottom_20p_percent"] = round(df_class.at[(score_type, class_id), "bottom_20p"] / stats["count"] * 100, 2)
            else:
                df_class.at[(score_type, class_id), "top_20p"] = np.nan
                df_class.at[(score_type, class_id), "bottom_20p"] = np.nan
                df_class.at[(score_type, class_id), "top_20p_percent"] = np.nan
                df_class.at[(score_type, class_id), "bottom_20p_percent"] = np.nan
                
        # end for class_id
        
        score_type_mask = (df_class.index.get_level_values("score_type") == score_type) & (df_class.index.get_level_values("class_id") != 0)
        masked_col = df_class.loc[score_type_mask, "mean"]
        df_class.loc[score_type_mask, "grade_class_rank"] = series_or_item(masked_col.rank(method='min', ascending=False))

    # end for score_type
    return df_class

def generate_segemented_class_statistics(df, all_score_types, do_use_original_scores):
    """
    Returns:
        df with segmented class statistics added.
        Rows: multi-index (score_type, class_id) with class_id=0 representing overall statistics.
        Columns: 0-10, 11-20, ..., 141-150
    """
    all_classes_plus_0 = list(df["class_id"].unique()) + [0]  # Add 0 for overall statistics
    all_classes_plus_0 = sorted(all_classes_plus_0)  # Sort classes for consistent order
    index = pd.MultiIndex.from_product(
        [all_score_types, all_classes_plus_0],
        names=["score_type", "class_id"]
    )
    df_segmented = pd.DataFrame(columns=[f"{i}-{i+9}" for i in range(0, 151, 10)], index=index)
    
    
    df_segmented = df_segmented.fillna(0)  # Initialize with zeros
    df_segmented = df_segmented.astype(int)  # Ensure integer type for counts
    for score_type in all_score_types:
        col_to_analyze = (tocol(score_type), get_score_tag(score_type, do_use_original_scores))

        for class_id in all_classes_plus_0:
            if class_id == 0:
                class_mask = df["class_id"].notna()
            else:
                class_mask = (df["class_id"] == class_id)
            
            masked_col = df.loc[class_mask, col_to_analyze]
            # 跳过全空数据（可能因为某班不选某科）
            if masked_col.empty or masked_col.isna().all():
                if (tocol(score_type), class_id) in df_segmented.index:
                    df_segmented.drop((tocol(score_type), class_id), inplace=True)
                continue

            # Segment the scores into bins of 10
            bins = pd.cut(masked_col, bins=range(0, 161, 10), right=False, include_lowest=True)
            counts = bins.value_counts().sort_index()
            # Fill the segmented DataFrame with counts
            for bin_range, count in counts.items():
                bin_label = f"{bin_range.left}-{bin_range.right - 1}"
                df_segmented.at[(tocol(score_type), class_id), bin_label] = count

    # Remove all-zero columns, then replace 0 with NaN to avoid visual clutter
    df_segmented = df_segmented.loc[:, (df_segmented != 0).any(axis=0)]
    df_segmented = df_segmented.replace(0, np.nan)

    return df_segmented

def format_table_data(df, grade_level, format_str, has_subject_selection):
    df[("student_number", "")] = df.apply(
        lambda row: format_full_student_number(row, grade_level, format_str),
        axis=1
    )
    if has_subject_selection:
        df[("subject_combination", "")] = df[("subject_combination", "")].apply(
            lambda x: format_combo_string(Combo(x))
        )
    else:
        df.drop(columns=[("subject_combination", "")], inplace=True, errors='ignore')
        
    df[("class_id", "")] = df[("class_id", "")].apply(
        lambda x: format_class_name(x)
    )

def format_full_student_number(row, grade_level, format_str):
    full_student_number = format_str
    if "cc" in format_str:
        class_id_2dig = str(row[("class_id", "")]).zfill(2)
        full_student_number = full_student_number.replace("cc", class_id_2dig)
    if "ss" in format_str:
        student_number_2dig = str(row[("student_number", "")]).zfill(2)
        full_student_number = full_student_number.replace("ss", student_number_2dig)
    
    if "gg" in format_str:
        grade_level_2dig = str(grade_level).zfill(2)
        full_student_number = full_student_number.replace("gg", grade_level_2dig)
    elif "g" in format_str:
        grade_level_1dig = str(grade_level)[-1]
        full_student_number = full_student_number.replace("g", grade_level_1dig)
    
    return full_student_number

def make_column_key(column_index):
    if not isinstance(column_index, tuple):
        raise ValueError("Column index must be a tuple.")
    
    is_subject = not column_index[1] == ""
    
    key1 = 0
    metadata_order = ["student_number", "name", "class_id", "subject_combination"]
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

def series_or_item(series):
    """
    Helper function to return the only item when the series has only one item.
    This is to avoid assigning a Series to a single cell in DataFrame.
    """
    if isinstance(series, pd.Series) and len(series) == 1:
        return series.iloc[0]
    
    return series