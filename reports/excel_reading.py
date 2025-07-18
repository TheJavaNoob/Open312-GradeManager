import pandas as pd
import os
from typing import Optional

def read_excel_file(file_path: str) -> pd.DataFrame:
    """
    Read the first sheet of an Excel file into a DataFrame.
    
    Returns:
        pd.DataFrame: DataFrame containing the data from the first sheet.
        Empty cells will be filled with NaN.
    
    Raises:
        FileNotFoundError: File does not exist.
        ValueError: Unsupported file format.
        Exception: Error reading the Excel file.
    """
    print(f"Reading Excel file: {file_path}")
    if not os.path.exists(file_path):
        raise FileNotFoundError(f"文件不存在: {file_path}")
    
    file_extension = os.path.splitext(file_path)[1].lower()
    if file_extension not in ['.xlsx', '.xls']:
        raise ValueError(f"不支持的文件格式: {file_extension}，请使用.xlsx或.xls文件")
    
    try:
        df = pd.read_excel(file_path, sheet_name=0) 
        print(f"成功读取文件: {file_path}, 数据行数: {len(df)}")
        return df
    except Exception as e:
        raise Exception(f"读取Excel文件时发生错误: {str(e)}")

def get_sheet_names(file_path: str) -> list:
    if not os.path.exists(file_path):
        raise FileNotFoundError(f"文件不存在: {file_path}")
    
    file_extension = os.path.splitext(file_path)[1].lower()
    if file_extension not in ['.xlsx', '.xls']:
        raise ValueError(f"不支持的文件格式: {file_extension}，请使用.xlsx或.xls文件")
    
    try:
        excel_file = pd.ExcelFile(file_path)
        return excel_file.sheet_names
    except Exception as e:
        raise Exception(f"获取工作表名称时发生错误: {str(e)}")