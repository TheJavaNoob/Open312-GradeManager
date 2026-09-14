from typing import cast
import pandas as pd

from database.database_reading import read_student_records_by_names_as_dict
from database.database_writing import write_classes_table, write_exam_info, write_many_grade_records, write_many_statistics_records, write_or_overwrite_person, write_student_record, write_subjects_in_exam
from models.exams_models import ExamInfo
from models.grades_models import *
from models.subject_dataclass_helpers import get_subjects_from_combo_and_grade_level, get_total_score_type, tocol
from reports.data_formatting import get_subject_abbr_lookup_dict

SIX_SUBJECT_INFERENCE_THRESHOLD = 0.8

def preprocess_and_save_data(df_raw, exam_name, exam_date, creator):
    df, grade_level, has_subject_selection, subjects_included, classes_included, cols_to_read, import_warnings = parse_headers(df_raw)
    
    exam_info = ExamInfo(
        id=0,# Placeholder ID, will be set by database_writing.py
        name=exam_name,
        exam_date= pd.to_datetime(exam_date),
        grade_level= grade_level,
        has_subject_selection= has_subject_selection,
        creator= creator,
        subjects_included= subjects_included,
        created_at= datetime.now()
    )

    updated_record_count = find_or_create_student_record(df, exam_info)
    
    grade_records, statistics_records = generate_score_statistic_records(df, cols_to_read, exam_info)

    
    # Below are database writing operations, db is assumed to be open
    # They are executed as late as possible to catch all data errors before writing
    
    exam_id = write_exam_info(exam_info)
    update_records_with_exam_id(exam_id, grade_records, statistics_records)
    
    # The grade_records and statistics_records will NOT have their IDs set, but we are not using them anyway
    print(f"Writing {len(grade_records)} grade records and {len(statistics_records)} statistics records for exam ID {exam_id}")
    write_many_grade_records(grade_records)
    write_many_statistics_records(statistics_records)
    
    # Write subjects in exam
    write_subjects_in_exam(exam_id, subjects_included)
    
    # Write classes in exam
    write_classes_table(classes_included)
    
    return exam_id, subjects_included, updated_record_count, import_warnings
    

def parse_headers(df_raw):
    """
    Parse the headers of the raw dataframe. Extract columns to the processed dataframe.
    
    Returns:
        df: pd.DataFrame - Processed dataframe with multi-index columns
        grade_level: int - Parsed grade level from student numbers
        has_subject_selection: bool - Whether the exam has subject selection
        subjects_included: set(ScoreType) - Set of included subjects
    """
    df = pd.DataFrame(columns=pd.MultiIndex.from_tuples([("name","")]))
    grade_level = 0
    has_subject_selection = False
    classes_included = set()
    
    headers = df_raw.columns.tolist()
    # Find name
    parse_name(df_raw, df, headers)
    
    grade_level, classes_included = parse_student_number(df_raw, df, "gccss")
    
    has_subject_selection_column = parse_subject_combo(df_raw, df)
            
    subjects_included, cols_to_read = parse_subjects_and_statistics(
        df_raw,
        df,
        has_subject_selection_column,
        grade_level,
    )

    has_subject_selection, import_warnings = infer_subject_combinations(
        df,
        grade_level,
        subjects_included,
        has_subject_selection_column,
    )
    if has_subject_selection and not has_subject_selection_column:
        # 未注明科目数的“总分排名”此前会按九科解析，推断选科后应视为六科排名。
        total9_name = tocol(ScoreType.TOTAL9)
        total6_name = tocol(ScoreType.TOTAL6)
        df.columns = pd.MultiIndex.from_tuples([
            (total6_name, statistic) if score_type == total9_name else (score_type, statistic)
            for score_type, statistic in df.columns
        ])
        cols_to_read = [
            (ScoreType.TOTAL6, statistic) if score_type == ScoreType.TOTAL9 else (score_type, statistic)
            for score_type, statistic in cols_to_read
        ]
    
    return df, grade_level, has_subject_selection, subjects_included, classes_included, cols_to_read, import_warnings


def infer_subject_combinations(
    df: pd.DataFrame,
    grade_level: int,
    subjects_included: set[ScoreType],
    has_subject_selection_column: bool,
):
    """根据非空成绩推断整张表或组合字段缺失行的六科选科。"""
    academic_subjects = set(range(ScoreType.CHINESE, ScoreType.GEOGRAPHY + 1))
    included_academic_subjects = {int(subject) for subject in subjects_included if subject <= ScoreType.GEOGRAPHY}

    if grade_level < 4 or df.empty:
        return has_subject_selection_column, []

    if has_subject_selection_column:
        missing_combo_mask = df[("subject_combination", "")] == Combo.NONE
        if not missing_combo_mask.any():
            return True, []
    elif included_academic_subjects != academic_subjects:
        # 整列组合缺失时，只有九科成绩列齐全才能把空值可靠地视为“未选该科”。
        return False, []

    score_presence_by_row = {}
    subject_counts = []
    for row_index, row in df.iterrows():
        present_subjects = set()
        for subject_value in academic_subjects:
            subject = ScoreType(subject_value)
            score_columns = [
                (tocol(subject), tocol(StatisticType.ORIGINAL_SCORE)),
                (tocol(subject), tocol(StatisticType.NORMALIZED_SCORE)),
            ]
            if any(column in df.columns and pd.notna(row.at[column]) for column in score_columns):
                present_subjects.add(subject)
        score_presence_by_row[row_index] = present_subjects
        subject_counts.append(len(present_subjects))

    six_subject_count = sum(count == 6 for count in subject_counts)
    six_subject_ratio = six_subject_count / len(subject_counts)
    if not has_subject_selection_column and six_subject_ratio < SIX_SUBJECT_INFERENCE_THRESHOLD:
        return False, []

    if not has_subject_selection_column:
        df[("subject_combination", "")] = int(Combo.NONE)
        target_row_indexes = set(df.index)
    else:
        target_row_indexes = set(df.index[missing_combo_mask])

    unresolved_records = []
    elective_subjects = {
        ScoreType.PHYSICS,
        ScoreType.HISTORY,
        ScoreType.CHEMISTRY,
        ScoreType.BIOLOGY,
        ScoreType.POLITICS,
        ScoreType.GEOGRAPHY,
    }

    for position, (row_index, present_subjects) in enumerate(score_presence_by_row.items(), start=1):
        if row_index not in target_row_indexes:
            continue

        count = len(present_subjects)
        combo = Combo.NONE
        if count == 6:
            combo_value = to_combo_id([subject.value for subject in present_subjects.intersection(elective_subjects)])
            try:
                combo = Combo(combo_value)
            except ValueError:
                pass

        if combo == Combo.NONE:
            unresolved_records.append(f"第{position}行 {df.at[row_index, ('name', '')]}（{count}科）")
        df.at[row_index, ("subject_combination", "")] = int(combo)

    df[("subject_combination", "")] = df[("subject_combination", "")].astype("int64")
    warnings = []
    if unresolved_records:
        warnings.append(
            "以下记录的有效文化科目数不等于六科，无法推断选科组合，请核对：" + "、".join(unresolved_records)
        )

    return True, warnings

def parse_name(df_raw, df, headers):
    if "姓名" in headers and not df_raw["姓名"].empty:
        df[("name","")] = df_raw["姓名"]
        
        if df[("name","")].isnull().any():
            line_num = df[("name","")].isnull().idxmax() + 1
            raise ValueError(f"[第{line_num}行] 姓名列中存在空值")
        
        if df[("name","")].duplicated().any():
            dupe_mask = df[("name","")].duplicated(keep=False)
            duplicated_names = df.loc[dupe_mask, ("name", "")].unique()
            raise ValueError(f"姓名列中存在重复的姓名: {', '.join(duplicated_names)}")
    else:
        raise ValueError("未找到姓名列，请确认第一行包含所有表头")

def parse_student_number(df_raw, df, format_str):
    """
    format_str: "g" for grade level, "c" for class_id, "s" for student_number.
    Number of characters in each part should match the expected length, but <=2.
    Side Effects:
        Updates the DataFrame with class_id and student_number.
    """
    headers = df_raw.columns.tolist()
    full_student_number_format = "gccss"  # May replace based on user input or config
    num_digits = len(full_student_number_format)
    full_student_number_col:pd.Series | None = None
    
    if f"{num_digits}位学号" in headers and not df_raw[f"{num_digits}位学号"].empty:
        full_student_number_col = df_raw[f"{num_digits}位学号"]
    elif "学号" in headers and not df_raw["学号"].empty:
        student_number = str(df_raw["学号"].iloc[0])
        
        if len(student_number) == num_digits:
            full_student_number_col = df_raw["学号"]
        else:
            raise ValueError(f"{num_digits}位学号列的长度不匹配")
        
    else:
        raise ValueError(f"未找到{num_digits}位学号列")
    
    if full_student_number_col is None:
        raise ValueError(f"未找到有效的{num_digits}位学号列")
    
    if full_student_number_col.isnull().any():
        raise ValueError(f"学号列中存在空值，请检查数据")

    # Parse the full student number into class_id, student_number, and grade_level
    grade_level_mask = [i for i, char in enumerate(format_str) if char == 'g']
    class_id_mask = [i for i, char in enumerate(format_str) if char == 'c']
    student_number_mask = [i for i, char in enumerate(format_str) if char == 's']
    
    if len(class_id_mask) > 2 or len(student_number_mask) > 2 or len(grade_level_mask) > 2:
        raise ValueError("学号格式错误")
    
    full_student_number_col = full_student_number_col.astype(str)
    
    class_id = full_student_number_col.str[class_id_mask[0]:class_id_mask[-1]+1].astype(int) if class_id_mask else None
    student_number = full_student_number_col.str[student_number_mask[0]:student_number_mask[-1]+1].astype(int) if student_number_mask else None
    grade_levels = full_student_number_col.str[grade_level_mask[0]:grade_level_mask[-1]+1].astype(int) if grade_level_mask else None

    if class_id is not None:
        df[("class_id", "")] = class_id
        classes_included = set(int(i) for i in class_id.unique() if i > 0)
    if student_number is not None:
        df[("student_number", "")] = student_number
    if grade_levels is not None:
        grade_level = grade_levels.iloc[0]
        for i, student_number in enumerate(full_student_number_col):
            if int(student_number[0]) != grade_level:
                raise ValueError(f"[第{i+1}行] 学号的年级{student_number[0]}与第一行年级{grade_level}不一致")
            
    return grade_level,classes_included

def parse_subjects_and_statistics(df_raw, df, has_subject_selection, grade_level):
    """    
    Side Effects:
        Updates the DataFrame with subjects and statistics.
    """
    headers = df_raw.columns.tolist()
    all_subject_abbr:dict = get_subject_abbr_lookup_dict()
    subjects_included:set = set()
    cols_to_read = []
    # 1. Check for individual subjects
    for col in headers:
        # 1.1 Check for English speaking
        if "听" in col or "说" in col:
            subjects_included.add(ScoreType.ENGLISH_SPEAKING)
            df[("english_speaking", "original_score")] = df_raw[col].astype(float)
            continue
            
        # 1.2 Check through all subject abbreviations
        for abbr in all_subject_abbr.keys():
            if col.startswith(abbr):
                subject:ScoreType = all_subject_abbr[abbr]
                
                # 稀疏成绩列可能被 pandas 识别为 object；仅在存在无法转换的非空值时忽略。
                numeric_values = pd.to_numeric(df_raw[col], errors="coerce")
                if (df_raw[col].notna() & numeric_values.isna()).any():
                    continue

                subjects_included.add(subject)
                
                statistic_type:Optional[StatisticType] = StatisticType.ORIGINAL_SCORE
                if "赋" in col:
                    statistic_type = StatisticType.NORMALIZED_SCORE
                elif "班排" in col:
                    statistic_type = StatisticType.CLASS_RANK
                elif "级排" in col:
                    statistic_type = StatisticType.GRADE_RANK
                elif "市排" in col:
                    statistic_type = StatisticType.CITY_RANK
                elif "区排" in col:
                    statistic_type = StatisticType.DISTRICT_RANK
                elif "排" in col:
                    # grade rank by default
                    statistic_type = StatisticType.GRADE_RANK
                    
                df[(tocol(subject), tocol(statistic_type))] = numeric_values.astype(float)
                
                if statistic_type != StatisticType.ORIGINAL_SCORE:
                    cols_to_read.append((subject, statistic_type))
        
    # 2. Check for statistics of total scores
    for col in headers:
        if "排" in col and not (col[0] in all_subject_abbr.keys()):
            score_type = None
            if "三" in col:
                score_type = ScoreType.TOTAL3
            elif "四" in col:
                score_type = ScoreType.TOTAL4
            elif "六" in col:
                score_type = ScoreType.TOTAL6
            elif "九" in col:
                score_type = ScoreType.TOTAL9
            elif "七" in col:
                score_type = ScoreType.TOTAL7
            else:
                # if has subject selection, total 6
                subjects_sanitized = [s for s in subjects_included if s < ScoreType.TOTAL3]
                if has_subject_selection and grade_level >= 4 and len(subjects_sanitized) == 9:
                    score_type = ScoreType.TOTAL6
                elif 1 <= grade_level <= 3 and len(subjects_sanitized) == 7:
                    score_type = ScoreType.TOTAL7
                elif not has_subject_selection and grade_level >= 4 and len(subjects_sanitized) == 9:
                    score_type = ScoreType.TOTAL9
                else:
                    score_type = ScoreType.TOTAL_INCOMPLETE
            
            statistic_type:Optional[StatisticType] = StatisticType.ORIGINAL_SCORE
            if "班" in col:
                statistic_type = StatisticType.CLASS_RANK
            elif "级" in col:
                statistic_type = StatisticType.GRADE_RANK
            elif "市" in col:
                statistic_type = StatisticType.CITY_RANK
            elif "区" in col:
                statistic_type = StatisticType.DISTRICT_RANK
            else:
                statistic_type = StatisticType.GRADE_RANK  # Default to grade rank
            
            df[(tocol(score_type), tocol(statistic_type))] = df_raw[col].astype(float)
            
            if statistic_type != StatisticType.ORIGINAL_SCORE:
                cols_to_read.append((score_type, statistic_type))

    return subjects_included, cols_to_read

def parse_subject_combo(df_raw, df):
    """
    Side Effects:
        Updates the DataFrame with subject combinations.
    """
    headers = df_raw.columns.tolist()
    combo_col:pd.Series | None = None
    
    for col in headers:
        if "组合" in col:
            combo_col = df_raw[col]
            break
    
    if combo_col is None:
        has_subject_selection = False
    else:
        has_subject_selection = True
        for i, combo in enumerate(combo_col):
            is_blank_combo = (
                pd.isna(combo)
                or combo == 0
                or (isinstance(combo, str) and combo.strip() in {"", "0"})
            )
            if is_blank_combo:
                df.loc[i, ("subject_combination", "")] = Combo.NONE
            elif isinstance(combo, str):
                try:
                    df.loc[i, ("subject_combination", "")] = parse_combo_string(combo.strip())
                except ValueError as e:
                    raise ValueError(f"[第{i+1}行] {str(e)}")
            else:
                raise ValueError(f"[第{i+1}行] 选科组合格式不正确")
        df[("subject_combination", "")] = df[("subject_combination", "")].astype("int64") 
        
    return has_subject_selection
            
def parse_combo_string(combo_str: str) -> Combo:
    if not combo_str:
        return Combo.NONE
    combo_str = combo_str.replace("史", "历")
    combo_map = get_subject_abbr_lookup_dict()
    combo_value = 0
    for char in combo_str:
        if char in combo_map:
            combo_value |= (1 << combo_map[char])
        else:
            raise ValueError(f"未知科目字符: {char}")
    try:
        return Combo(combo_value)
    except ValueError:
        raise ValueError(f"无效的选科组合: {combo_str}")

def find_or_create_student_record(df: pd.DataFrame, exam_info: ExamInfo) -> int:
    """
    Side Effects:
        Updates the DataFrame with student numbers from existing records or creates new records.
        May write new Person and StudentRecord entries to the database.
    """
    has_subject_selection = exam_info.has_subject_selection
    
    student_records_dict = read_student_records_by_names_as_dict(df[("name","")].tolist())
    updated_record_count = 0
    
    
    for name, record in student_records_dict.items():
        record: Optional[StudentRecord]
        mask = df[("name", "")] == name
        row_index = df[mask].index[0]  # Get the actual index
        row = df.loc[row_index]
        if record is not None:
            # Compare existing record with the new one
            student_record_id = record.id
            new_record = StudentRecord(
                id=record.id,
                person_id=record.person_id,
                class_id=row[("class_id", "")],
                student_number=row[("student_number", "")],
                name=name,
                subject_combination=row[("subject_combination", "")] if ("subject_combination", "") in row else Combo.NONE,
                grade_level=exam_info.grade_level,
                created_at=exam_info.exam_date
            )
            if not compare_student_record(record, new_record, has_subject_selection):
                # Update existing record, new_record.id will be overwritten
                student_record_id = write_student_record(new_record)
                
                # Only update the person record if the new record is newer than the existing one
                if record.created_at <= exam_info.exam_date:
                    new_person = Person(
                        id=record.person_id,
                        name=name,
                        latest_record_id=student_record_id
                    )
                    # Update person record with latest student record ID
                    write_or_overwrite_person(new_person)
                
                updated_record_count += 1
            
            df.loc[row_index, ("student_record_id", "")] = student_record_id
        else:
            # Create a person record
            new_person = Person(
                id=0,  # Placeholder ID, will be set by database_writing.py
                name=name,
                latest_record_id=0  # Placeholder, will be set later
            )
            person_id = write_or_overwrite_person(new_person)
            # Create a new student record
            new_record = StudentRecord(
                id=0,  # Placeholder ID, will be set by database_writing.py
                person_id=person_id,
                class_id=row[("class_id", "")],
                student_number=row[("student_number", "")],
                name=name,
                subject_combination= row[("subject_combination", "")] if ("subject_combination", "") in row else Combo.NONE,
                grade_level=exam_info.grade_level,
                created_at=exam_info.exam_date
            )
            student_record_id = write_student_record(new_record)
            new_person.latest_record_id = student_record_id
            # Update the person record with the latest student record ID
            write_or_overwrite_person(new_person)
            
            updated_record_count += 1
            
            df.loc[row_index, ("student_record_id", "")] = student_record_id
            
    print(f"Total student records added: {updated_record_count}")
    return updated_record_count
            
def compare_student_record(old: StudentRecord, new: StudentRecord, has_subject_selection) -> bool:
    base = (
        old.person_id == new.person_id and
        old.class_id == new.class_id and
        old.student_number == new.student_number and
        old.name == new.name and
        old.grade_level >= new.grade_level # Considered same if new record is older (smaller grade level)
    )
    if not has_subject_selection or new.subject_combination == Combo.NONE:
        # Exception: We don't consider a change in subject combination if the new one is NONE
        # Because this may be an incomplete exam where subject combination is not applicable
        return base
    else:
        return base and old.subject_combination == new.subject_combination

def generate_score_statistic_records(df: pd.DataFrame, cols_to_read, exam_info:ExamInfo) -> tuple[list[GradeRecord], list[StatisticRecord]]:
    has_subject_selection = exam_info.has_subject_selection
    grade_level = exam_info.grade_level
    subjects_included = exam_info.subjects_included
    
    if not subjects_included:
        raise ValueError("没有找到任何科目，请检查数据")
    
    grade_records:list[GradeRecord] = []
    statistics_records:list[StatisticRecord] = []
    for rowid, row in df.iterrows():
        i = cast(int, rowid)
        row:pd.Series
        
        subjects_expected = set()
        if has_subject_selection:
            combo:Combo = Combo(row[("subject_combination", "")])
            if combo == Combo.NONE:
                # 推断失败的异常记录仍保留已有成绩，但不参与选科总分计算。
                subjects_expected = subjects_included
            else:
                subjects_expected = get_subjects_from_combo_and_grade_level(combo, grade_level)
                subjects_expected = subjects_expected.intersection(subjects_included)
        else:
            subjects_expected = subjects_included
        
        if ScoreType.ENGLISH_SPEAKING in subjects_included:
            subjects_expected.add(ScoreType.ENGLISH_SPEAKING)

        for subject in list(subjects_expected):
            # Check for original score
            if (tocol(subject), tocol(StatisticType.ORIGINAL_SCORE)) in df.columns:
                if pd.isna(row.at[(tocol(subject), "original_score")]):
                    continue  # Skip missing scores
                
                grade_records.append(
                    GradeRecord(
                        id=0,# Placeholder, will be set later
                        exam_id=0,  # Placeholder, will be set later
                        student_record_id=row.at[("student_record_id","")],
                        subject_id=subject,
                        score=row.at[(tocol(subject), "original_score")],
                    )
                )

        # Read any additional statistics
        for subject, statistic_type in cols_to_read:
            col = (tocol(subject), tocol(statistic_type))
            if col in df.columns:
                # Check for missing statistics
                if pd.isna(row.at[col]):
                    continue  # Skip missing statistics
                
                statistics_records.append(
                    StatisticRecord(
                        id=0,  # Placeholder, will be set later
                        exam_id=0,  # Placeholder, will be set later
                        student_id=row.at[("student_record_id","")],
                        score_type_id=subject,
                        statistic_type_id= statistic_type,
                        value=row.at[col]
                    )
                )
                
    return grade_records, statistics_records

def update_records_with_exam_id(exam_id: int, grade_records: list[GradeRecord], statistics_records: list[StatisticRecord]):
    """
    Side Effects:
        Updates the exam_id field in the grade_records and statistics_records.
    """
    for record in grade_records:
        record.exam_id = exam_id
    
    for record in statistics_records:
        record.exam_id = exam_id
