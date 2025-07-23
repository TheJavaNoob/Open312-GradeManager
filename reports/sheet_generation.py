from aem import con
import pandas as pd
import numpy as np
from typing import Optional
from models.grades_models import ScoreType, Combo
from models.exams_models import ExamInfo, SubsheetType
from models.subject_dataclass_helpers import (
    get_score_tag, 
    get_all_score_types_sorted,
    tocol,
    combo_has_subject,
    series_or_item,
    get_subjects_from_combo_and_grade_level
)
from reports.data_formatting import format_subject_name, format_table_data

def build_class_dataframe(df, exam_info: ExamInfo):
    """
    Returns:
        df with class statistics added.
        Rows: multi-index (score_type, class_id) with class_id=0 representing overall statistics.
        Columns: count, mean, median, std, min, max
    """
    # Unpack needed info
    subjects_included = exam_info.subjects_included
    totals_included = exam_info.totals_included
    assert subjects_included is not None and totals_included is not None, "考试信息中未包含科目列表"
    
    all_score_types = get_all_score_types_sorted(subjects_included, totals_included, include_misc_subjects=False)
    do_use_original_scores = exam_info.do_use_original_scores

    all_classes_plus_0 = list(df["class_id"].unique()) + [0]  # Add 0 for overall statistics
    all_classes_plus_0 = sorted(all_classes_plus_0)  # Sort classes for consistent order
    score_types_str = [tocol(score_type) for score_type in all_score_types]
    
    # Initialize columns and indices
    index = pd.MultiIndex.from_product(
            [score_types_str, all_classes_plus_0],
            names=["score_type", "class_id"]
        )
    df_class = pd.DataFrame(columns=[
        "count", "mean", "median", "std", "min", "max", "grade_class_rank", "top_20p", "bottom_20p", "top_20p_percent", "bottom_20p_percent"
    ], index=index)
    
    # Ensure NO multi-index in columns
    df_class.columns = pd.Index(df_class.columns, name="statistics")

    for score_type in score_types_str:
        col_to_analyze = (score_type, get_score_tag(exam_info,score_type))
        
        for class_id in all_classes_plus_0:
            if class_id == 0:
                class_mask = df["class_id"].notna()
            else:
                class_mask = (df["class_id"] == class_id)
            
            if col_to_analyze not in df.columns:
                # If the column does not exist, skip this score type and class
                continue
            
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

def build_segmented_dataframe(df, exam_info: ExamInfo):
    """
    Returns:
        df with segmented class statistics added.
        Rows: multi-index (score_type, class_id) with class_id=0 representing overall statistics.
        Columns: 0-10, 11-20, ..., 141-150
    """
    # Unpack needed info
    subjects_included = exam_info.subjects_included
    assert subjects_included is not None, "考试信息中未包含科目列表"
    do_use_original_scores = exam_info.do_use_original_scores
    

    all_classes_plus_0 = list(df["class_id"].unique()) + [0]  # Add 0 for overall statistics
    all_classes_plus_0 = sorted(all_classes_plus_0)  # Sort classes for consistent order
    score_types_str = [tocol(score_type) for score_type in subjects_included]
    
    # Initialize columns and indices
    index = pd.MultiIndex.from_product(
        [score_types_str, all_classes_plus_0],
        names=["score_type", "class_id"]
    )
    
    df_segmented = pd.DataFrame(columns=["count"] + [f"{i}-{i+9}" for i in range(0, 151, 10)], index=index)

    # Initialize table
    df_segmented = df_segmented.fillna(0)  # Initialize with zeros
    df_segmented = df_segmented.astype(int)  # Ensure integer type for counts


    for score_type in score_types_str:
        col_to_analyze = (score_type, get_score_tag(exam_info, score_type))

        for class_id in all_classes_plus_0:
            if class_id == 0:
                class_mask = df["class_id"].notna()
            else:
                class_mask = (df["class_id"] == class_id)
            
            if col_to_analyze not in df.columns:
                continue
            masked_col = df.loc[class_mask, col_to_analyze]
            # 跳过全空数据（可能因为某班不选某科）
            if masked_col.empty or masked_col.isna().all():
                if (score_type, class_id) in df_segmented.index:
                    df_segmented.drop((score_type, class_id), inplace=True)
                continue
            
            # Add count column
            df_segmented.at[(score_type, class_id), "count"] = masked_col.count()

            # Segment the scores into bins of 10
            bins = pd.cut(masked_col, bins=range(0, 161, 10), right=False, include_lowest=True)
            counts = bins.value_counts().sort_index()
            
            # Fill the segmented DataFrame with counts
            for bin_range, count in counts.items():
                bin_label = f"{bin_range.left}-{bin_range.right - 1}"
                df_segmented.at[(score_type, class_id), bin_label] = count
            
    # Remove all-zero columns, then replace 0 with NaN to avoid visual clutter
    df_segmented = df_segmented.loc[:, (df_segmented != 0).any(axis=0)]
    df_segmented = df_segmented.replace(0, np.nan)

    return df_segmented

def get_subsheet_subdataframes(subsheet: SubsheetType, df: pd.DataFrame, exam_info: ExamInfo):
    subjects_included = exam_info.subjects_included
    totals_included = exam_info.totals_included
    has_subject_selection = exam_info.has_subject_selection
    assert subjects_included is not None and totals_included is not None, "考试信息中未包含科目列表"
    
    subsheet_type = subsheet.subsheet_type
    target_dataframes = []
    name = ""
    
    if subsheet_type == "grade_totals_rank":
        name = "总分级排表"
        for total_type in totals_included:
            if (tocol(total_type), "total_score") in df.columns:
                if has_subject_selection and {ScoreType.PHYSICS, ScoreType.HISTORY}.issubset(subjects_included):
                    phys_mask = df["subject_combination"].apply(lambda combo: combo_has_subject(combo, ScoreType.PHYSICS))
                    hist_mask = df["subject_combination"].apply(lambda combo: combo_has_subject(combo, ScoreType.HISTORY))
                    df_total_phys = df.loc[phys_mask, [("name", ""), ("student_number", ""), ("class_id", ""), (tocol(total_type), "total_score"), (tocol(total_type), "grade_rank")]].copy()
                    df_total_hist = df.loc[hist_mask, [("name", ""), ("student_number", ""), ("class_id", ""), (tocol(total_type), "total_score"), (tocol(total_type), "grade_rank")]].copy()
                    
                    if df_total_phys.empty or df_total_hist.empty:
                        continue
                    
                    df_total_phys.sort_values(by=(tocol(total_type), "total_score"), ascending=False, inplace=True)
                    df_total_hist.sort_values(by=(tocol(total_type), "total_score"), ascending=False, inplace=True)
                    
                    df_total_phys.reset_index(drop=True, inplace=True)
                    df_total_hist.reset_index(drop=True, inplace=True)

                    df_total_phys.rename(columns={"grade_rank": "grade_rank_phys"}, inplace=True)
                    df_total_hist.rename(columns={"grade_rank": "grade_rank_hist"}, inplace=True)

                    format_table_data(df_total_phys, exam_info, format_str="ss")
                    format_table_data(df_total_hist, exam_info, format_str="ss")

                    target_dataframes.append(df_total_phys)
                    target_dataframes.append(df_total_hist)
                else:
                    df_total = df.loc[:, [("name", ""), ("student_number", ""), ("class_id", ""), (tocol(total_type), "total_score"), (tocol(total_type), "grade_rank")]].copy()
                    
                    if df_total.empty:
                        continue
                    
                    df_total.sort_values(by=(tocol(total_type), "total_score"), ascending=False, inplace=True)
                    df_total.reset_index(drop=True, inplace=True)
                    format_table_data(df_total, exam_info, format_str="ss")
                    
                    target_dataframes.append(df_total)
    
    elif subsheet_type == "grade_subjects_rank":
        name = "各科级排表"
        for subject in subjects_included:
            score_to_use = get_score_tag(exam_info, subject)
            if (tocol(subject), score_to_use) in df.columns:
                df_subject = df.loc[:,[("name",""), ("student_number", ""), ("class_id", ""), (tocol(subject), score_to_use), (tocol(subject), "grade_rank")]].copy()
                
                # Drop empty rows for subjects
                df_subject.dropna(subset=[(tocol(subject), score_to_use)], inplace=True)
                df_subject.sort_values(by=(tocol(subject), "grade_rank"), ascending=True, inplace=True)
                df_subject.reset_index(drop=True, inplace=True)
                format_table_data(df_subject, exam_info, format_str="ss")
                
                target_dataframes.append(df_subject)
    
    elif subsheet_type == "class_ranks":
        # Class rank for each subject and total
        name = "班级排名表"
        class_id = subsheet.class_id
        assert class_id is not None, "班级ID不能为空"
        class_mask = (df["class_id"] == class_id)
        for score_type in get_all_score_types_sorted(subjects_included, totals_included, include_misc_subjects=False):
            col_to_analyze = (tocol(score_type), get_score_tag(exam_info, score_type))
            if col_to_analyze in df.columns:
                df_class_rank = df.loc[class_mask, [("name", ""), ("student_number", ""), ("class_id", ""), col_to_analyze, (tocol(score_type), "class_rank")]].copy()
                df_class_rank.dropna(subset=[col_to_analyze], inplace=True)
                
                if df_class_rank.empty:
                    # If the class has no data for this subject, skip it
                    continue
                
                df_class_rank.sort_values(by=col_to_analyze, ascending=False, inplace=True)
                df_class_rank.reset_index(drop=True, inplace=True)
                
                format_table_data(df_class_rank, exam_info, format_str="ss")
                
                target_dataframes.append(df_class_rank)
    
    return target_dataframes, name

def build_subsheet_dataframes(df, subsheets_included: list[SubsheetType], exam_info: ExamInfo):
    """
    Generates subsheets based on the provided subsheets_included list.
    Each subsheet is generated based on the exam_info and the current DataFrame df.
    """
    subsheets: list[tuple[str, pd.DataFrame]] = []
    
    for subsheet in subsheets_included:
        cutoff: Optional[int] = subsheet.cutoff
        
        # Get target DataFrames and sort column
        target_dataframes, name = get_subsheet_subdataframes(subsheet, df, exam_info)
        
        # Initialize the result DataFrame
        df_result = pd.DataFrame()
        
        # Process each target DataFrame
        for df_target in target_dataframes:
            
            # Concatenate with spacing column if needed
            df_result = pd.concat([
                df_result,
                # Empty column for spacing
                pd.DataFrame({("", ""): [""] * len(df_target)}) if len(df_result.columns) > 0 else None,
                df_target
            ], axis=1)
        
        # Apply cutoff if specified
        if cutoff is not None and len(df_result) > cutoff and cutoff > 0:
            df_result = df_result.head(cutoff)
        
        # Add to subsheets with appropriate name
        subsheets.append((name, df_result))

    return subsheets

def build_absence_dataframe(df, exam_info: ExamInfo):
    # Unpack needed info
    has_subject_selection = exam_info.has_subject_selection
    grade_level = exam_info.grade_level
    assert exam_info.subjects_included is not None, "考试信息中未包含科目列表"
    subjects_included = exam_info.subjects_included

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

def build_trend_dataframe(list_exam_data: list[tuple[pd.DataFrame, ExamInfo]], student_name: str) -> pd.DataFrame:
    """
    Generates a trend sheet for a specific student across multiple exams.
    Each row is a subject, each column is an exam.
    """
    # Run through all exam info to determine subjects
    score_types_included = set()
    for _, exam_info in list_exam_data:
        if exam_info.subjects_included is not None:
            score_types_included.update(exam_info.subjects_included)
            
            if exam_info.totals_included is not None:
                score_types_included.update(exam_info.totals_included)
            
                
    score_types_included = sorted(list(score_types_included))
    
    # Initialize df
    df_trend = pd.DataFrame(
            columns=[exam_info.id for df, exam_info in list_exam_data]
        )
    df_trend.index = pd.MultiIndex(levels=[[],[]], codes=[[],[]], names=["score_type", "statistic_type"])

    for df, exam_info in list_exam_data:
        if student_name not in df["name"].values:
            continue
        
        student_row = df[df["name"] == student_name]
        
        if student_row.empty:
            continue
        
        student_row = student_row.iloc[0]  # Get the first row, should only be one
        
        # Run through each subject and fill in the trend DataFrame
        for score_type in score_types_included:
            score_tag = get_score_tag(exam_info, score_type)
            
            # Populate scores and totals
            if (tocol(score_type), score_tag) not in df.columns:
                continue
            
            score = student_row.at[(tocol(score_type), score_tag)]
            df_trend.at[(score_type, score_tag), exam_info.id] = score

            # Populate grade rank
            if (tocol(score_type), "grade_rank") not in df.columns:
                continue
            grade_rank = student_row.at[(tocol(score_type), "grade_rank")]
            
            df_trend.at[(score_type, "grade_rank"), exam_info.id] = grade_rank
            
            
    # Drop all empty rows
    df_trend.dropna(how='all', inplace=True, axis=0)
    
    # Sort level 0 by score type
    df_trend = df_trend.sort_index(level=0, sort_remaining=False)
    # Sort level 1 by:


    df_trend = df_trend.reindex(index=sorted(df_trend.index, key=make_index_key))

    # Reindex level 0 to string
    df_trend.index = pd.MultiIndex.from_tuples(
        [(tocol(ScoreType(score_type)), score_tag) for score_type, score_tag in df_trend.index],
        names=["score_type", "statistic_type"]
    )
    
    # Reindex columns to exam name
    # Note: this is not done earlier because names may not be unique, and non-ascii name lookup may be risky
    df_trend.columns = pd.Index([exam_info.name for _, exam_info in list_exam_data], name="exam_id")

    return df_trend

def make_index_key(row_index: tuple):
    level2_keys = ["original_score", "normalized_score", "total_score", "grade_rank"]
    
    return (
        row_index[0], 
        level2_keys.index(row_index[1]) if row_index[1] in level2_keys else len(level2_keys)
    )