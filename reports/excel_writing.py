import enum
from tracemalloc import start
from turtle import st, width
import openpyxl
import openpyxl.styles
import openpyxl.utils
from sqlalchemy import column
from streamlit import form
from models.exams_models import ExamInfo
from models.grades_models import StudentRecord
from models.subject_dataclass_helpers import tocol
from reports.data_formatting import format_class_name, format_combo_string, format_full_student_number, format_subject_name, get_translation_dict
import pandas as pd

def assemble_exam_workbook(df_dict, cohort_name, exam_info):
    wb = openpyxl.Workbook()

    main_ws = wb.active
    format_excel_headers(df_dict["main"])
    generate_main_sheet(df_dict["main"], main_ws, exam_info, cohort_name)
    
    class_ws = wb.create_sheet(title="班级数据统计表")
    format_excel_headers(df_dict["class"])
    generate_class_sheet(df_dict["class"], class_ws)

    segmented_ws = wb.create_sheet(title="分段数据统计表")
    format_excel_headers(df_dict["segmented"])
    # Same structure as class sheet, reuse the function
    generate_class_sheet(df_dict["segmented"], segmented_ws)

    if not df_dict["absence"].empty:
        absent_ws = wb.create_sheet(title="缺考名单")
        format_excel_headers(df_dict["absence"])
        generate_absent_sheet(df_dict["absence"], absent_ws)

    # If subsheets are included, create a sheet for each
    if "subsheets" in df_dict:
        for subsheet_name, df_subsheet in df_dict["subsheets"]:
            if not df_subsheet.empty:
                print(f"Creating subsheet: {subsheet_name}")
                subsheet_ws = wb.create_sheet(title=subsheet_name)
                format_excel_headers(df_subsheet, compress=True)
                generate_subsheet(df_subsheet, subsheet_ws)

    return wb

def assemble_trends_workbook(list_trend_data, grade_level):
    """
    Assemble the trends workbook from a list of DataFrames.
    Each DataFrame corresponds to a student's trend data.
    """
    wb = openpyxl.Workbook()

    # Remove the default sheet created by openpyxl
    if "Sheet" in wb.sheetnames:
        wb.remove(wb["Sheet"])

    for idx, trend_data in enumerate(list_trend_data):
        student_record:StudentRecord = trend_data["student"]
        df_trend = trend_data["dataframe"]

        ws = wb.create_sheet(title=student_record.name)
        format_excel_headers(df_trend, compress=True)
        generate_trend_sheet(ws, df_trend, student_record, grade_level)
    
    return wb

def generate_trend_sheet(ws, df_trend, student_record: StudentRecord, grade_level):
    # Write student metadata
    ws['A1'] = "姓名"
    ws['B1'] = student_record.name

    ws['A2'] = "学号"
    ws['B2'] = format_full_student_number(student_record.class_id, student_record.student_number, grade_level=grade_level, format_str="gccss")

    ws['A3'] = "选科组合"
    ws['B3'] = format_combo_string(student_record.subject_combination)

    start_row = 5  # Start writing data from row 5

    # Write the header row, starting from column 3
    for col_idx, header in enumerate(df_trend.columns, start=3):
        cell = ws.cell(row=start_row, column=col_idx, value=header)
        cell.alignment = openpyxl.styles.Alignment(horizontal="center")
        cell.font = openpyxl.styles.Font(bold=True)
        ws.column_dimensions[openpyxl.utils.get_column_letter(col_idx)].width = calculate_column_width(header)
    
    # Write index columns, starting from start_row
    for idx, (score_type, statistic_type) in enumerate(df_trend.index, start=start_row + 1): # Leave 1 for headers
        cell1 = ws.cell(row=idx, column=1, value=score_type)
        cell2 = ws.cell(row=idx, column=2, value=statistic_type)
        
        cell1.alignment = openpyxl.styles.Alignment(vertical="center")
        cell2.alignment = openpyxl.styles.Alignment(vertical="center")
        
        cell1.font = openpyxl.styles.Font(color="FF0000", bold=True)
        cell2.font = openpyxl.styles.Font(color="FF0000", bold=True)


    # Merge cells for first column (score type)
    score_types = [score_type for score_type, _ in df_trend.index]
    merge_cells_by_value(ws, score_types, start_row + 1, 1, direction='column')

    # Write the DataFrame to the worksheet
    for r_idx, ((subject, score_type), row) in enumerate(df_trend.iterrows(), start=start_row + 1):
        for c_idx, value in enumerate(row, start=3):
            # Leave first row for metadata, second row for headers
            ws.cell(row=r_idx, column=c_idx, value=value)
            
    # Align everything center, all borders
    for col in ws.columns:
        for r_idx, cell in enumerate(col, start=start_row):
            if cell.value is not None and not pd.isna(cell.value):
                cell.alignment = openpyxl.styles.Alignment(horizontal="center")
                cell.border = openpyxl.styles.Border(
                    left=openpyxl.styles.Side(style='thin'),
                    right=openpyxl.styles.Side(style='thin'),
                    top=openpyxl.styles.Side(style='thin'),
                    bottom=openpyxl.styles.Side(style='thin')
                )
                
    

def format_excel_headers(df, compress: bool = False):
    translation_dict = get_translation_dict()
    
    # If columns are MultiIndex, translate both levels
    if isinstance(df.columns, pd.MultiIndex):
        if not compress:
            df.columns = pd.MultiIndex.from_tuples(
                [(translation_dict.get(top, top), translation_dict.get(sub, sub)) for top, sub in df.columns]
            )
        else:
            df.columns = [translation_dict.get(f"{top}_{sub}", f"{top}_{sub}") if sub != "" else translation_dict.get(top, top) for top, sub in df.columns]
    else:
        # If single index, do translation for column names
        df.columns = [translation_dict.get(col, col) for col in df.columns]

    # If index is MultiIndex, format it
    if isinstance(df.index, pd.MultiIndex):
        if df.index.names[1] == "class_id":
            df.index = pd.MultiIndex.from_tuples(
                [(translation_dict.get(top, top), format_class_name(int(sub))) for top, sub in df.index]
            )
        else:
            df.index = pd.MultiIndex.from_tuples(
                [(translation_dict.get(top, top), translation_dict.get(sub, sub)) for top, sub in df.index]
            )
            
def generate_main_sheet(df, ws, exam_info: ExamInfo, cohort_name):
    """
    Generate a worksheet for the cohort data.
    """
    ws.title = "年级成绩大表"
    has_subject_selection = exam_info.has_subject_selection
    
    font_emphasis = openpyxl.styles.Font(color="FF0000", bold=True, size=12)
    
    # Additional information row (row 1)
    ws['A1'] = f"考试日期"
    ws['A1'].font = openpyxl.styles.Font(color="FF0000", bold=True)
    ws['B1'] = exam_info.exam_date.strftime("%Y-%m-%d") if exam_info.exam_date else "未设置"
    ws['B1'].alignment = openpyxl.styles.Alignment(horizontal="center")
    ws['B1'].font = font_emphasis
    
    ws['C1'] = cohort_name
    ws['C1'].alignment = openpyxl.styles.Alignment(horizontal="center")
    ws['C1'].font = font_emphasis
    
    data_start = 5  if has_subject_selection else 4
    ws.merge_cells(start_row=1, start_column=3, end_row=1, end_column=data_start - 1)
    
    ws.row_dimensions[1].height =25
    
    # merge the rest of the row from H1 to the end of the columns
    ws.merge_cells(start_row=1, start_column=data_start, end_row=1, end_column=len(df.columns))
    ws.cell(row=1, column=data_start, value=exam_info.name)
    ws.cell(row=1, column=data_start).alignment = openpyxl.styles.Alignment(horizontal="center")
    ws.cell(row=1, column=data_start).font = openpyxl.styles.Font(color="FF0000", bold=True, size=14)
    
    # Write the header row (row 2-3)
    for col_idx, (top, sub) in enumerate(df.columns, start=1):
        cell = ws.cell(row=2, column=col_idx, value=top)
        cell.alignment = openpyxl.styles.Alignment(horizontal="center")
        cell.font = font_emphasis
        if sub:
            sub_cell = ws.cell(row=3, column=col_idx, value=sub)
            sub_cell.alignment = openpyxl.styles.Alignment(horizontal="center")
            sub_cell.font = font_emphasis
            
        col_name = sub if sub != "" else top
        ws.column_dimensions[openpyxl.utils.get_column_letter(col_idx)].width = calculate_column_width(col_name)

    ws.row_dimensions[2].height = 25
    
    if not has_subject_selection:
        ws.column_dimensions['C'].width = calculate_column_width(cohort_name)

    # Merge cells for row 2
    top_headers = [top for top, _ in df.columns]
    merge_cells_by_value(ws, top_headers, 2, 1, direction='row')
    
    # Vertically merge header for the first few columns
    for col in range(1, data_start):
        # Start at row 2 because row 1 is metadata
        ws.merge_cells(start_row=2, start_column=col, end_row=3, end_column=col)
        cell = ws.cell(row=2, column=col)
        cell.alignment = openpyxl.styles.Alignment(horizontal="center", vertical="center")
    
    # Write data rows
    for idx, row in df.iterrows():
        row_idx = idx + 4  # Start from row 3 to leave space for headers
        for col_idx, value in enumerate(row, start=1):
            cell = ws.cell(row=row_idx, column=col_idx, value=value)
        
    # Align everything center, all borders
    for col in ws.columns:
        for cell in col:
            cell.alignment = openpyxl.styles.Alignment(horizontal="center")
            cell.border = openpyxl.styles.Border(
                left=openpyxl.styles.Side(style='thin'),
                right=openpyxl.styles.Side(style='thin'),
                top=openpyxl.styles.Side(style='thin'),
                bottom=openpyxl.styles.Side(style='thin')
            )
    
    # Increase font size for certain columns
    for col_idx, col_name in enumerate(df.columns, start=1):
        if col_name[0] in ["姓名", "学号"] or "分" in col_name[1]:
            for row in range(4, len(df) + 4):
                cell = ws.cell(row=row, column=col_idx)
                cell.font = openpyxl.styles.Font(size=12)
            
    # Set decimal places to max 1
    
    return ws

def generate_class_sheet(df_class, ws):
    """
    Generate a worksheet for the class data.
    """
    # Write the header row, starting from column 3
    for col_idx, header in enumerate(df_class.columns.to_flat_index(), start=3):
        cell = ws.cell(row=1, column=col_idx, value=header)
        cell.alignment = openpyxl.styles.Alignment(horizontal="center")
        cell.font = openpyxl.styles.Font(color="FF0000", bold=True)
        ws.column_dimensions[openpyxl.utils.get_column_letter(col_idx)].width = calculate_column_width(header)
    
    # Write index columns
    for idx, (subject, class_name) in enumerate(df_class.index, start=2):
        ws.cell(row=idx, column=1, value=subject)
        ws.cell(row=idx, column=2, value=class_name)

    # Set index row styles
    for cell in ws['A'] + ws['B']:
        cell.alignment = openpyxl.styles.Alignment(horizontal="center", vertical="center")
        cell.font = openpyxl.styles.Font(color="FF0000", bold=True)
        
        
    # Merge cells for first column (subject name)
    subjects = [subject for subject, _ in df_class.index]
    merge_cells_by_value(ws, subjects, 2, 1, direction='column')
            
    # Write data rows
    for idx, ((class_name, subject), row) in enumerate(df_class.iterrows()):
        row_idx = idx + 2  # Start from row 2 to leave space for headers
        for col_idx, value in enumerate(row, start=3):
            ws.cell(row=row_idx, column=col_idx, value=value)
    
    # Align everything center, all borders
    for col in ws.columns:
        for cell in col:
            cell.alignment = openpyxl.styles.Alignment(horizontal="center")
            cell.border = openpyxl.styles.Border(
                left=openpyxl.styles.Side(style='thin'),
                right=openpyxl.styles.Side(style='thin'),
                top=openpyxl.styles.Side(style='thin'),
                bottom=openpyxl.styles.Side(style='thin')
            )

    return ws

def generate_absent_sheet(df_absent, ws):
    ws.title = "缺考名单"
    
    # Write the header row
    headers = ["姓名", "学号", "班级", "缺考科目"]
    for col_idx, header in enumerate(headers, start=1):
        cell = ws.cell(row=1, column=col_idx, value=header)
        cell.alignment = openpyxl.styles.Alignment(horizontal="center")
        cell.font = openpyxl.styles.Font(color="FF0000", bold=True)
        ws.column_dimensions[openpyxl.utils.get_column_letter(col_idx)].width = calculate_column_width(header)
    
    # Write data rows
    for idx, row in df_absent.iterrows():
        row_idx = idx + 2  # Start from row 2 to leave space for headers
        ws.cell(row=row_idx, column=1, value=row["姓名"])
        ws.cell(row=row_idx, column=2, value=row["学号"])
        ws.cell(row=row_idx, column=3, value=row["班级"])
        ws.cell(row=row_idx, column=4, value=row["缺考科目"])
    
    # Align everything center, all borders
    for col in ws.columns:
        for cell in col:
            cell.alignment = openpyxl.styles.Alignment(horizontal="center")
            cell.border = openpyxl.styles.Border(
                left=openpyxl.styles.Side(style='thin'),
                right=openpyxl.styles.Side(style='thin'),
                top=openpyxl.styles.Side(style='thin'),
                bottom=openpyxl.styles.Side(style='thin')
            )
    
    return ws

def generate_subsheet(df, ws):
    """
    Generate a worksheet for a specific subsheet.
    """
    # Write the header row
    for col_idx, header in enumerate(df.columns, start=1):
        cell = ws.cell(row=1, column=col_idx, value=header)
        cell.alignment = openpyxl.styles.Alignment(horizontal="center")
        cell.font = openpyxl.styles.Font(color="FF0000", bold=True)
        ws.column_dimensions[openpyxl.utils.get_column_letter(col_idx)].width = calculate_column_width(header)
        
    # Write data rows from df as is
    for idx, row in df.iterrows():
        row_idx = idx + 1
        for col_idx, value in enumerate(row, start=1):
            cell = ws.cell(row=row_idx + 1, column=col_idx, value=value)
            cell.alignment = openpyxl.styles.Alignment(horizontal="center")
    
    # Align everything center, all borders
    for col in ws.columns:
        for cell in col:
            if cell.value is not None and not pd.isna(cell.value):
                cell.alignment = openpyxl.styles.Alignment(horizontal="center")
                cell.border = openpyxl.styles.Border(
                    left=openpyxl.styles.Side(style='thin'),
                    right=openpyxl.styles.Side(style='thin'),
                    top=openpyxl.styles.Side(style='thin'),
                    bottom=openpyxl.styles.Side(style='thin')
                )
                # If cell header is "", no horizontal border
                if col[0].value == "":
                    cell.border = openpyxl.styles.Border(
                        left=openpyxl.styles.Side(style='none'),
                        right=openpyxl.styles.Side(style='none'),
                        top=openpyxl.styles.Side(style='none'),
                        bottom=openpyxl.styles.Side(style='none')
                    )
    
    return ws

def calculate_column_width(name):
    # Calculate the width of a column based on the length of the name
    if name == "姓名":
        return 13
    elif name == "学号":
        return 8 # Change to flex based on actual student number length in the future
    elif name == "缺考科目":
        return 30
    elif name == "班级":
        return 6
    elif name == "总分":
        return 7
    else:
        # ASCII characters - width 1, non-ASCII characters - width 2
        width = 0
        for char in name:
            if ord(char) > 127:
                width += 2
            else:
                width += 1
        return max(6, width + 2)

def merge_cells_by_value(ws, values, start_row, start_col, direction='row'):
    """
    Merge cells in a worksheet based on consecutive equal values.
    
    Args:
        ws: openpyxl worksheet
        values: list of values to check for merging
        start_row: starting row number (1-indexed)
        start_col: starting column number (1-indexed)
        direction: 'row' to merge horizontally, 'column' to merge vertically
    """
    merge_start = 0
    previous_value = None
    
    for idx, value in enumerate(values):
        if value != previous_value:
            if previous_value is not None and merge_start < idx - 1:
                if direction == 'row':
                    ws.merge_cells(
                        start_row=start_row, start_column=start_col + merge_start,
                        end_row=start_row, end_column=start_col + idx - 1
                    )
                else:  # direction == 'column'
                    ws.merge_cells(
                        start_row=start_row + merge_start, start_column=start_col,
                        end_row=start_row + idx - 1, end_column=start_col
                    )
            previous_value = value
            merge_start = idx
    
    # Merge the last block if needed
    if previous_value is not None and merge_start < len(values) - 1:
        if direction == 'row':
            ws.merge_cells(
                start_row=start_row, start_column=start_col + merge_start,
                end_row=start_row, end_column=start_col + len(values) - 1
            )
        else:  # direction == 'column'
            ws.merge_cells(
                start_row=start_row + merge_start, start_column=start_col,
                end_row=start_row + len(values) - 1, end_column=start_col
            )

    