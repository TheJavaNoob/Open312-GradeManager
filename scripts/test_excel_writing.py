from datetime import datetime
import os
import sqlite3
import sys
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from database.database_reading import read_cohort_name_by_id, read_exam_data_by_id
from reports.data_analysis import analyze_data


from database.database_conn import open_db
from reports.excel_writing import assemble_exam_workbook

if True:
    with open_db("2025g"):
        df, exam_info, subjects_included = read_exam_data_by_id(6)
        df, df_absent, df_class, df_segmented = analyze_data(df, exam_info, set(subjects_included))
        cohort_name = read_cohort_name_by_id("2025g")

        wb = assemble_exam_workbook(df, df_class, cohort_name, exam_info)
        
        output_dir = Path(__file__).parent.parent / "temp_data"
        output_dir.mkdir(parents=True, exist_ok=True)
        output_file = output_dir / "test_excel_gen2.xlsx"
        
        wb.save(output_file)


def make_rank_key(row):
    """
    Create a rank key based on the row data.
    
    Args:
        row: A row of data from the DataFrame
        
    Returns:
        A tuple representing the rank key
    """
    # Example rank key based on 'A' and 'B' columns
    key = (row["A"], row["B"])
    print(f"Rank key for row {row.name}: {key}")  # Debugging output
    return key

# import pandas as pd
# df = pd.DataFrame({
#     "A": [1, 2, 3, 4, 5, 5, -1],
#     "B": [2, 3, 4, 5, 6, 7, 8]
# })
# mask = df["A"] > 3
# rank_key = df.apply(make_rank_key, axis=1)
# ranked = rank_key.rank(method='min', ascending=False)
# df.loc[mask, "A_rank"] = ranked
# print(df)

