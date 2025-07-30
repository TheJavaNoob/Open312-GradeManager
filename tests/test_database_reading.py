import os
import sys


sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from database.database_conn import open_db
from database.database_reading import read_exam_data_by_id
from reports.data_analysis import analyze_data
from services.exams import get_exam_data_as_json
from services.cohorts import get_classes_as_json

if False:
    exam_id = 2  # Example exam ID
    with open_db("2025g"):
        df, exam_info, subjects_included = read_exam_data_by_id(exam_id)
        df, df_absence, df_class, df_segmented = analyze_data(df, exam_info, set(subjects_included))

    with open("scripts/output.csv", "w") as f:
        # Save the DataFrame to a CSV file
        df.to_csv(f, index=False)

    with open("scripts/segmented_output.txt", "w") as f:
        f.write(df_segmented.to_string())

    with open("scripts/absence_output.txt", "w") as f:
        f.write(df_absence.to_string())

    with open("scripts/class_output.txt", "w") as f:
        f.write(df_class.to_string())
        
print(get_classes_as_json("2025g"))
# get_exam_data_as_json("2025g", 2, False)