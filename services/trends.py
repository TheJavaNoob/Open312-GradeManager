import json
from pathlib import Path
from numpy import average
import pandas as pd

from database.database_conn import open_db
from database.database_reading import read_all_exam_info, read_exam_data_by_id, read_exam_info_by_id, read_score_types_by_exam_id, read_student_records_by_names_as_dict
from models.exams_models import ExamInfo
from models.grades_models import Combo, ScoreType, StatisticType, StudentRecord
from models.subject_dataclass_helpers import get_score_tag, get_subjects_from_combo_and_grade_level, get_subjects_from_total, infer_totals_included, tocol
from reports.data_analysis import analyze_data_for_trend
from reports.data_formatting import format_included_subjects, format_subject_name
from reports.excel_writing import assemble_trends_workbook
from reports.sheet_generation import build_trend_dataframe

list_exam_data: list[tuple[pd.DataFrame, ExamInfo]] = []

def populate_exam_data_map(exam_ids:list[int]):
    global list_exam_data
    
    set_exam_ids = set([exam.id for _, exam in list_exam_data])
    
    # Read exam data from the database and cache it
    for exam_id in exam_ids:
        if not exam_id in set_exam_ids:
            df, exam_info = read_exam_data_by_id(exam_id)

            analyze_data_for_trend(df, exam_info)

            if df is not None and exam_info is not None:
                list_exam_data.append((df, exam_info))
                set_exam_ids.add(exam_id)

    # Delete exams that are not in the exam_ids list to avoid cache bloat
    list_exam_data = [item for item in list_exam_data if item[1].id in exam_ids]
    
    # Sort by exam date
    list_exam_data.sort(key=lambda x: x[1].exam_date)
    
    

def get_trends_report(cohort_id, student_names:list[str], exam_ids:list[int]) -> None:
    global list_exam_data
    
    with open_db(cohort_id):
        populate_exam_data_map(exam_ids)
        
        if not list_exam_data:
            raise ValueError("未能获取所选的考试数据")
        
        student_records = read_student_records_by_names_as_dict(student_names)

        list_trend_data: list[dict] = []
        for student_name in student_names:
            trend_data = {
                "student": student_records[student_name],
                "dataframe": build_trend_dataframe(list_exam_data, student_name)
            }
            list_trend_data.append(trend_data)

        wb = assemble_trends_workbook(list_trend_data)
    
    # Save the workbook to a file
    output_dir = Path(__file__).parent.parent / "exports"
    output_dir.mkdir(parents=True, exist_ok=True)
    # Find the next available filename
    i = 1
    output_file = output_dir / f"成绩档案_{i}.xlsx"
    while output_file.exists():
        i += 1
        output_file = output_dir / f"成绩档案_{i}.xlsx"

    wb.save(output_file)

def get_trends_data(cohort_id:str, student_names, exam_ids, score_type:ScoreType, statistic_type:StatisticType):
    global list_exam_data

    if score_type == ScoreType.MAX_TOTAL_RANK and statistic_type not in {
        StatisticType.CLASS_RANK,
        StatisticType.GRADE_RANK,
    }:
        raise ValueError("总分排名只支持班排或级排")
    
    with open_db(cohort_id):
        populate_exam_data_map(exam_ids)
        
        if not list_exam_data:
            raise ValueError("未能获取所选的考试数据")
        
        list_trends_data = []
        for student_name in student_names:
            # Get the trend data for the student
            trends_data = {
                "student_name": student_name,
                "values": []
            }
            for exam_df, exam_info in list_exam_data:
                exam_score_type = score_type
                if score_type == ScoreType.MAX_TOTAL_RANK:
                    totals_included = infer_totals_included(exam_info)
                    # 只聚合完整的高中六科/九科总分，三四科总分视为缺失。
                    if ScoreType.TOTAL6 in totals_included:
                        exam_score_type = ScoreType.TOTAL6
                    elif ScoreType.TOTAL9 in totals_included:
                        exam_score_type = ScoreType.TOTAL9
                    else:
                        trends_data["values"].append(None)
                        continue

                student_row = exam_df.loc[exam_df[("name", "")] == student_name]
                
                if student_row.empty:
                    trends_data["values"].append(None)
                    continue
                
                student_row = student_row.iloc[0]

                if statistic_type == StatisticType.ORIGINAL_SCORE:
                    statistic_type_str = get_score_tag(exam_info, exam_score_type)
                else:
                    statistic_type_str = tocol(statistic_type)

                if (tocol(exam_score_type), statistic_type_str) not in student_row or pd.isna(student_row.at[(tocol(exam_score_type), statistic_type_str)]):
                    trends_data["values"].append(None)
                    continue

                trends_data["values"].append(student_row.at[(tocol(exam_score_type), statistic_type_str)])

            list_trends_data.append(trends_data)

    return list_trends_data

def get_formatted_exam_trends_table(cohort_id: str) -> str:
    ret = []
    with open_db(cohort_id):
        exams:list[ExamInfo] = read_all_exam_info()
        exams.sort(key=lambda x: x.exam_date, reverse=False)
        for exam in exams:
            exam.subjects_included = read_score_types_by_exam_id(exam.id)
            
            formatted_exam = {
                "id": exam.id,
                "name": exam.name,
                "date": exam.exam_date.strftime("%Y-%m-%d"),
                # Below are NOT formatted for ease of reading
                "grade_level": exam.grade_level,
                "subjects": [subject.value for subject in exam.subjects_included],
                "subjects_str": format_included_subjects(exam.subjects_included),
                "totals": [total.value for total in infer_totals_included(exam)],
                "has_subject_selection": exam.has_subject_selection
            }
            ret.append(formatted_exam)
            
    return json.dumps(ret, ensure_ascii=False, indent=4)

def get_radar_data(cohort_id: str, exam_ids: list[int], student_names: list[str], statistic_type: StatisticType) -> dict:
    global list_exam_data
    
    with open_db(cohort_id):
        populate_exam_data_map(exam_ids)
        
        if not list_exam_data:
            raise ValueError("未能获取所选的考试数据")
        
    subjects_included = set()
    data_dict = {student: {} for student in student_names}
    # Walk through all exams 
    for student in student_names:
        for exam_df, exam_info in list_exam_data:
            student_row = exam_df.loc[exam_df[("name", "")] == student]
            
            if student_row.empty:
                continue
            
            student_row = student_row.iloc[0]
            combo = Combo(int(student_row.at[("subject_combination", "")])) if ("subject_combination", "") in student_row else Combo(0)
            # Collect all subjects included
            subjects_expected = get_subjects_from_combo_and_grade_level(combo, exam_info.grade_level)
            for subject in subjects_expected:
                
                # Translate the subject to the correct column name
                if statistic_type == StatisticType.ORIGINAL_SCORE:
                    statistic_type_str = get_score_tag(exam_info, subject)
                else:
                    statistic_type_str = tocol(statistic_type)
                
                if (tocol(subject), statistic_type_str) not in student_row:
                    continue
                
                # Only add if the subject is actually included in the exam
                subjects_included.add(subject)
                value = float(student_row.at[(tocol(subject), statistic_type_str)])

                # Normalize scores to 100 for 3 subjects
                if subject in {ScoreType.CHINESE, ScoreType.MATH, ScoreType.ENGLISH}\
                    and statistic_type == StatisticType.ORIGINAL_SCORE:
                    # Normalize scores for Chinese, Math, and English
                    value = value / 150 * 100 if value is not None else None
                
                # For ranks, convert to percentile, higher means better
                if statistic_type == StatisticType.GRADE_RANK:
                    count = exam_df[(tocol(subject), "grade_rank")].notna().count()
                    value = (count - value) / count * 100 if value is not None else None
                
                if statistic_type == StatisticType.CLASS_RANK:
                    class_filter = exam_df[("class_id", "")] == student_row.at[("class_id", "")]
                    count = exam_df[class_filter][(tocol(subject), "class_rank")].notna().count()
                    value = (count - value) / count * 100 if value is not None else None

                if subject not in data_dict[student]:
                    data_dict[student][subject] = []

                data_dict[student][subject].append(value)
    
    """
    data_dict has the following structure:
    {
        "student_name": {
            ScoreType.CHINESE: [score1, score2, ...],
            ScoreType.MATH: [score1, score2, ...],
        },
        "student_name2": {
            ScoreType.CHINESE: [score1, nan, ...],
            ...
        },...
    }
    radar_data has the following structure:
    {
        "subjects": ["Chinese", "Math", ...],
        "data": [
            {
                "student_name": "student_name",
                "values": [score1, score2, ...]  # scores for each subject
            },
            {
                "student_name": "student_name2",
                "values": [score1, None, ...]  # scores for each subject
            },
            ...
        ]
    }
    """

    list_subjects = sorted(subjects_included, key=lambda x: x.value)
    # Prepare the radar data dict
    radar_data = {
        "subjects": [format_subject_name(subject) for subject in list_subjects],
        "data": []
    }

    for student in student_names:
        radar_data["data"].append({
            "student_name": student,
            "values": [
                average(data_dict[student][subject]) if subject in data_dict[student] and data_dict[student][subject] else None
                for subject in list_subjects
            ]
        })

    return radar_data
