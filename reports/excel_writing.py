from tracemalloc import start
from turtle import st
import openpyxl
import openpyxl.styles
import openpyxl.utils
from sqlalchemy import column
from models.exams_models import ExamInfo
from reports.data_formatting import format_class_name, get_translation_dict
import pandas as pd

def assemble_exam_workbook(df, df_class, cohort_name, exam_info):
    wb = openpyxl.Workbook()

    main_ws = wb.active
    format_excel_headers(df)
    generate_main_sheet(df, main_ws, exam_info, cohort_name)
    
    class_ws = wb.create_sheet(title="班级数据统计表")
    format_excel_headers(df_class)
    generate_class_sheet(df_class, class_ws)

    return wb

def format_excel_headers(df):
    translation_dict = get_translation_dict()
    
    # If columns are MultiIndex, translate both levels
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = pd.MultiIndex.from_tuples(
            [(translation_dict.get(top, top), translation_dict.get(sub, sub)) for top, sub in df.columns]
        )
    else:
        # If single index, do translation for column names
        df.columns = [translation_dict.get(col, col) for col in df.columns]

    # If index is MultiIndex, format it as well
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
    
    # Set column widths, in pixels
    # A: number, based on the length of the first student number
    ws.column_dimensions['A'].width = min((len(str(df.at[0, ("学号", "")])) * 10 + 5) / 7, 8)
    # B: name: 13 units
    ws.column_dimensions['B'].width = 13
    # C: class: 9 units
    ws.column_dimensions['C'].width = 9
    if has_subject_selection:
        # D: combo: 9 units
        ws.column_dimensions['D'].width = 9
    
    data_start = 5  if has_subject_selection else 4
    
    # Other columns: 50px
    for col in range(data_start, len(df.columns) + 1):
        ws.column_dimensions[openpyxl.utils.get_column_letter(col)].width = 8
    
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
    ws.title = "班级成绩统计表"
    
    # Set column widths
    # A: Score type, depending on the longest index value
    ws.column_dimensions['A'].width = df_class.index.get_level_values(0).astype(str).str.len().max() * 2
    # B: Subject
    ws.column_dimensions['B'].width = df_class.index.get_level_values(1).astype(str).str.len().max() * 2

    # Rest of the columns: base 5 if integer, 6 if float, expand based on the length of the column name
    for col_idx, col_name in enumerate(df_class.columns, start=3):
        base_width = 5
        if df_class[col_name].dtype == 'float64':
            base_width = 6
        ws.column_dimensions[openpyxl.utils.get_column_letter(col_idx)].width = max(base_width, len(col_name) * 2 + 1)
        
    # Write the header row, starting from column 3
    for col_idx, header in enumerate(df_class.columns.to_flat_index(), start=3):
        cell = ws.cell(row=1, column=col_idx, value=header)
        cell.alignment = openpyxl.styles.Alignment(horizontal="center")
        cell.font = openpyxl.styles.Font(color="FF0000", bold=True)
    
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