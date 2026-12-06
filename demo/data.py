import json
import logging
import sqlite3
from io import BytesIO

import numpy as np
import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from database.database_conn import open_db
from database.database_init import init_cohort_database
from database.database_reading import read_all_exam_info, read_exam_data_by_id
from models.grades_models import Combo, ScoreType
from models.subject_dataclass_helpers import get_score_tag
from reports.data_analysis import analyze_data_for_trend
from reports.data_preprocessing import preprocess_and_save_data
from services.directories import COHORTS_DATA_DIR, init_directories

COHORT = "demo-v1"
SUBJECTS = [
    (ScoreType.CHINESE, "C", "Chinese", "语文", 150),
    (ScoreType.MATH, "M", "Mathematics", "数学", 150),
    (ScoreType.ENGLISH, "E", "English", "英语", 150),
    (ScoreType.PHYSICS, "F", "Physics", "物理", 100),
    (ScoreType.CHEMISTRY, "K", "Chemistry", "化学", 100),
    (ScoreType.BIOLOGY, "B", "Biology", "生物", 100),
    (ScoreType.HISTORY, "H", "History", "历史", 100),
    (ScoreType.POLITICS, "P", "Politics", "政治", 100),
    (ScoreType.GEOGRAPHY, "G", "Geography", "地理", 100),
]
EXAMS = [
    ("September Baseline", "2026-09-04"),
    ("October Assessment", "2026-10-09"),
    ("November Midterm", "2026-11-06"),
    ("December Assessment", "2026-12-04"),
]
FEATURES = [
    {"name": "Noah Lin", "label": "Steady progress", "description": "Follow improvement across four exams, including an absence in October."},
    {"name": "Emma Xu", "label": "Consistent performance", "description": "Compare a stable high performer with an improving classmate."},
    {"name": "Leo Chen", "label": "Subject strengths", "description": "Explore a strong mathematics profile and room to grow in English."},
]


def synthetic_frames():
    rng = np.random.default_rng(3122026)
    first_names = ["Alex", "Avery", "Blake", "Casey", "Drew", "Elliot", "Finley", "Harper", "Jamie", "Jordan", "Kai", "Logan", "Morgan", "Parker", "Quinn", "Reese", "Riley", "Rowan", "Sam", "Taylor"]
    surnames = ["Liu", "Wang", "Zhou", "Yang", "Wu", "Zhao"]
    baselines = rng.uniform(0.47, 0.86, 120)
    strengths = rng.normal(0, 0.045, (120, 9))
    physics_combos = [Combo.FKB, Combo.FKG, Combo.FBG]
    history_combos = [Combo.HPG, Combo.HBG, Combo.HBP, Combo.HKB]
    frames = []
    for exam_index, (name, date) in enumerate(EXAMS):
        records = []
        for index in range(120):
            class_id, number = index // 30 + 1, index % 30 + 1
            combos = physics_combos if class_id <= 2 else history_combos
            combo = combos[index % len(combos)]
            student_name = FEATURES[index]["name"] if index < 3 else f"{first_names[index % 20]} {surnames[index // 20]}"
            baseline = baselines[index] + exam_index * 0.012
            if index == 0:
                baseline = [0.53, 0.64, 0.75, 0.85][exam_index]
            elif index == 1:
                baseline = 0.87
            elif index == 2:
                baseline = 0.76
            record = {"姓名": student_name, "学号": f"5{class_id:02}{number:02}", "选科组合": "".join(item[3][0] for item in SUBJECTS if combo.value & (1 << item[0].value))}
            for subject_index, (subject, _, _, chinese, maximum) in enumerate(SUBJECTS):
                selected = subject.value <= 3 or bool(combo.value & (1 << subject.value))
                fraction = baseline + strengths[index, subject_index] + rng.normal(0, 0.018)
                if index == 2:
                    fraction += 0.19 if subject == ScoreType.MATH else (-0.16 if subject == ScoreType.ENGLISH else 0)
                record[chinese] = round(float(np.clip(fraction, 0.2, 0.98)) * maximum, 1) if selected else np.nan
            # A selected subject missing on one exam is an absence, never zero.
            if (index == 0 and exam_index == 1) or (index == 76 and exam_index == 2):
                record["英语"] = np.nan
            records.append(record)
        frames.append((name, date, pd.DataFrame(records)))
    return frames


def ensure_seed():
    init_directories()
    destination = COHORTS_DATA_DIR / f"{COHORT}.sqlite"
    if destination.exists():
        with sqlite3.connect(destination) as connection:
            if connection.execute("SELECT COUNT(*) FROM exam_info").fetchone()[0] == 4:
                return
    # Publish only a fully built seed. No production file is copied or modified.
    staging_id = f"{COHORT}-building"
    staging = COHORTS_DATA_DIR / f"{staging_id}.sqlite"
    staging.unlink(missing_ok=True)
    init_cohort_database(staging_id, "Synthetic Class of 2028")
    try:
        with open_db(staging_id) as connection:
            for name, date, frame in synthetic_frames():
                preprocess_and_save_data(frame, name, date, "Open312 Demo")
            connection.execute("UPDATE cohorts SET id = ?", (COHORT,))
            connection.commit()
        staging.replace(destination)
    finally:
        staging.unlink(missing_ok=True)


def number(value):
    return None if pd.isna(value) else round(float(value), 1)


def build_catalog():
    ensure_seed()
    catalog = {"meta": {"subjects": [{"key": subject.name.lower(), "code": code, "name": name, "maximum": maximum} for subject, code, name, _, maximum in SUBJECTS], "exams": [], "students": [], "featured": FEATURES}, "exams": {}}
    # Legacy process-global DB state is used only during single-threaded startup.
    # Request handlers operate on immutable-by-convention snapshots instead.
    with open_db(COHORT):
        exams = sorted(read_all_exam_info(), key=lambda exam: exam.exam_date)
        for exam in exams:
            raw, info = read_exam_data_by_id(exam.id)
            catalog["meta"]["exams"].append({"id": exam.id, "name": exam.name, "date": exam.exam_date.strftime("%Y-%m-%d")})
            for mode in ["converted", "raw"]:
                frame = raw.copy(deep=True)
                mode_info = info.model_copy(deep=True)
                mode_info.do_use_original_scores = mode == "raw"
                analyze_data_for_trend(frame, mode_info)
                rows = []
                for _, row in frame.iterrows():
                    combo = Combo(int(row[("subject_combination", "")]))
                    scores, originals, ranks = {}, {}, {}
                    for subject, code, _, _, _ in SUBJECTS:
                        key = subject.name.lower()
                        scores[key] = number(row.get((key, get_score_tag(mode_info, subject)), np.nan))
                        originals[key] = number(row.get((key, "original_score"), np.nan))
                        ranks[key] = number(row.get((key, "grade_rank"), np.nan))
                    total = number(row.get(("total6", "total_score"), np.nan))
                    rows.append({
                        "id": int(row[("_student_record_id", "")]), "name": row[("name", "")],
                        "number": f'5{int(row[("class_id", "")]):02}{int(row[("student_number", "")]):02}',
                        "class_id": int(row[("class_id", "")]),
                        "track": "Physics" if combo.value & (1 << ScoreType.PHYSICS.value) else "History",
                        "combination": combo.name,
                        "scores": scores, "originals": originals, "ranks": ranks, "total": total,
                        "rank": number(row.get(("total6", "grade_rank"), np.nan)) if total is not None else None,
                        "class_rank": number(row.get(("total6", "class_rank"), np.nan)) if total is not None else None,
                        "absent": total is None,
                    })
                payload = {"id": exam.id, "name": exam.name, "date": exam.exam_date.strftime("%Y-%m-%d"), "mode": mode, "rows": rows}
                json.dumps(payload, allow_nan=False)
                catalog["exams"][(exam.id, mode)] = payload
    latest = catalog["exams"][(exams[-1].id, "converted")]
    catalog["meta"]["students"] = [{key: row[key] for key in ["id", "name", "number", "class_id", "track", "combination"]} for row in latest["rows"]]
    logging.getLogger("open312.demo").info("Synthetic sample snapshots ready")
    return catalog


def create_report(catalog, exam, include_summary, include_trends):
    workbook = Workbook()
    results = workbook.active
    results.title = "Results"
    results.append(["Student", "Student ID", "Class", "Track", "Combination"] + [code for _, code, _, _, _ in SUBJECTS] + ["Total / 750", "Track rank", "Class rank", "Status"])
    for row in exam["rows"]:
        results.append([row["name"], row["number"], f'Class {row["class_id"]}', row["track"], row["combination"]] + [row["scores"][subject.name.lower()] for subject, *_ in SUBJECTS] + [row["total"], row["rank"], row["class_rank"], "Absent subject" if row["absent"] else "Complete"])
    if include_summary:
        summary = workbook.create_sheet("Class summary")
        summary.append(["Class", "Track", "Students", "Complete totals", "Mean total", "Highest total"])
        for class_id in range(1, 5):
            rows = [row for row in exam["rows"] if row["class_id"] == class_id]
            totals = [row["total"] for row in rows if row["total"] is not None]
            summary.append([f"Class {class_id}", rows[0]["track"], len(rows), len(totals), round(sum(totals) / len(totals), 1) if totals else None, max(totals) if totals else None])
    if include_trends:
        trends = workbook.create_sheet("Score trends")
        trends.append(["Student", "Track", "Metric"] + [item["name"] for item in catalog["meta"]["exams"]])
        for student in catalog["meta"]["students"]:
            for metric, label in [("total", "Total / 750"), ("rank", "Track rank")]:
                values = [next(row for row in catalog["exams"][(item["id"], exam["mode"])]["rows"] if row["id"] == student["id"])[metric] for item in catalog["meta"]["exams"]]
                trends.append([student["name"], student["track"], label] + values)
    guide = workbook.create_sheet("Guide")
    notes = [
        ["Open312 Demo", "All student identities and scores are synthetic."],
        ["Exam", exam["name"]], ["Date", exam["date"]], ["Score mode", exam["mode"]],
        ["3 + 1 + 2", "Chinese, Mathematics, English + Physics or History + two other electives."],
        ["Converted scores", "K/B/P/G use this project's percentile conversion; other subjects retain raw scores."],
        ["Total", "Six selected subjects; maximum 750. A missing selected score leaves the total blank."],
        ["Track rank", "Total rank within Physics or History; ties follow the project's existing rules."],
        ["Class rank", "Total rank within the student's class."],
        ["Blank cells", "Subject not selected or absent; never substituted with zero."],
    ] + [[code, name] for _, code, name, _, _ in SUBJECTS]
    for note in notes:
        guide.append(note)
    for sheet in workbook:
        sheet.freeze_panes = "B2"
        sheet.auto_filter.ref = sheet.dimensions
        sheet.sheet_view.showGridLines = False
        for cell in sheet[1]:
            cell.fill = PatternFill("solid", fgColor="183A35")
            cell.font = Font(color="FFFFFF", bold=True)
        for index, column in enumerate(sheet.columns, 1):
            width = min(42, max(12, max(len(str(cell.value or "")) for cell in column) + 2))
            sheet.column_dimensions[get_column_letter(index)].width = width
        for row in sheet.iter_rows(min_row=2):
            for cell in row:
                cell.alignment = Alignment(vertical="top", wrap_text=True)
                if isinstance(cell.value, (float, int)):
                    cell.number_format = "0.#"
        sheet.row_dimensions[1].height = 26
    guide.column_dimensions["B"].width = 95
    output = BytesIO()
    workbook.save(output)
    return output.getvalue()
