from tracemalloc import start
from turtle import st, width
import openpyxl
import openpyxl.styles
import openpyxl.utils
from sqlalchemy import column
from models.exams_models import ExamInfo
from reports.data_formatting import format_class_name, get_translation_dict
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
    
    data_start = 5  if has_subject_selection else 4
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
    start_col = 1
    merge_start = start_col
    previous_value = None
    for col_idx in range(start_col, len(df.columns) + start_col):
        value = df.columns[col_idx - start_col][0]
        if value != previous_value:
            if previous_value is not None and merge_start < col_idx - 1:
                ws.merge_cells(
                    start_row=2, start_column=merge_start,
                    end_row=2, end_column=col_idx - 1
                )
            previous_value = value
            merge_start = col_idx

    # Merge the last block if needed
    if previous_value is not None and merge_start <= col_idx - 1:
        ws.merge_cells(
            start_row=2, start_column=merge_start,
            end_row=2, end_column=col_idx
        )
    
    # Vertically merge header for the first few columns
    for col in range(1, data_start):
        # Start at row 2 because row 1 is metadata
        ws.merge_cells(start_row=2, start_column=col, end_row=3, end_column=col)
        cell = ws.cell(row=2, column=col)
        cell.alignment = openpyxl.styles.Alignment(horizontal="center", vertical="center")
    
    # Write data rows
    for idx, row in df.iterrows():
        row_idx = idx + 4  # Start from row 3 to leave space for headers
        for col_idx, value in enumerate(row, start=start_col):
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
    start_row = 2
    merge_start = start_row
    previous_value = None
    for row_idx in range(start_row, len(df_class.index) + start_row):
        value = df_class.index[row_idx - start_row][0]
        if value != previous_value:
            if previous_value is not None and merge_start < row_idx - 1:
                ws.merge_cells(
                    start_row=merge_start, start_column=1,
                    end_row=row_idx - 1, end_column=1
                )
            previous_value = value
            merge_start = row_idx
            
    # Merge the last block if needed
    if previous_value is not None and merge_start < row_idx:
        ws.merge_cells(
            start_row=merge_start, start_column=1,
            end_row=row_idx, end_column=1
        )
            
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
    