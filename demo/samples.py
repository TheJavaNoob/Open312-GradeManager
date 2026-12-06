"""Versioned, read-only exam samples using the original import and calculation code."""
import json
import sqlite3
from io import BytesIO

import numpy as np
import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from database.database_conn import open_db
from database.database_init import init_cohort_database
from database.database_reading import read_exam_data_by_id
from demo.data import SUBJECTS, number, synthetic_frames
from models.grades_models import Combo, ScoreType
from reports.data_analysis import analyze_data_for_trend
from reports.data_formatting import format_combo_string
from reports.data_preprocessing import parse_headers, preprocess_and_save_data
from reports.excel_reading import read_excel_file
from services.directories import COHORTS_DATA_DIR, ROOT_DIR, init_directories

COHORT = "demo-v2"
SPECS = [
    {"id": 1, "name": "Grade 10 Midterm", "date": "2025-11-07", "grade": 10, "kind": "nine", "type": "Nine-subject exam", "subjects": "9 subjects", "description": "All students take the same nine subjects before subject selection. No elective conversion is applied."},
    {"id": 2, "name": "Grade 10 Final", "date": "2026-06-19", "grade": 10, "kind": "nine", "type": "Nine-subject exam", "subjects": "9 subjects", "description": "The same cohort completes Grade 10 before classes and student numbers are reassigned."},
    {"id": 3, "name": "Grade 11 Placement Exam", "date": "2026-09-04", "grade": 11, "kind": "selected", "type": "3+1+2 exam", "subjects": "6 per student", "description": "New classes, new student numbers, and selected subjects. The source file provides the combinations."},
    {"id": 4, "name": "Grade 11 Midterm", "date": "2026-11-06", "grade": 11, "kind": "inferred", "type": "3+1+2 · inferred", "subjects": "6 per student", "description": "The source has all nine subject columns but no combination column. Six non-empty scores identify most combinations; one incomplete row needs review."},
    {"id": 5, "name": "Grade 11 CME Quiz", "date": "2026-12-04", "grade": 11, "kind": "partial", "type": "Partial-subject exam", "subjects": "C / M / E", "description": "Only Chinese, Mathematics, and English are tested. Missing subject columns are not interpreted as subject choices."},
]
CORE_KEYS = {"Name": "姓名", "Student ID": "学号", "Subject combination": "选科组合"}
SOURCE_DIR = ROOT_DIR / "samples-v2"


def source_frames():
    names = synthetic_frames()[0][2]["姓名"].tolist()
    rng = np.random.default_rng(2026312)
    baselines = rng.uniform(0.48, 0.85, 120)
    strengths = rng.normal(0, 0.04, (120, 9))
    for spec_index, spec in enumerate(SPECS):
        records = []
        for index, name in enumerate(names):
            # A permutation models the whole-cohort reassignment without losing identity.
            slot = index if spec["grade"] == 10 else (index * 37 + 65) % 120
            class_id, seat = slot // 30 + 1, slot % 30 + 1
            group = [Combo.FKB, Combo.FKG, Combo.FBG] if class_id <= 2 else [Combo.HPG, Combo.HBG, Combo.HBP, Combo.HKB]
            combo = group[index % len(group)]
            record = {"Name": name, "Student ID": f'{spec["grade"] - 6}{class_id:02}{seat:02}'}
            if spec["kind"] == "selected":
                record["Subject combination"] = combo.name
            baseline = baselines[index] + spec_index * 0.012
            if index == 0:
                baseline = [0.52, 0.60, 0.68, 0.79, 0.85][spec_index]
            elif index == 1:
                baseline = 0.85
            for subject_index, (subject, code, _, _, maximum) in enumerate(SUBJECTS):
                if spec["kind"] == "partial" and subject.value > 3:
                    continue
                selected = spec["kind"] == "nine" or subject.value <= 3 or bool(combo.value & (1 << subject.value))
                fraction = baseline + strengths[index, subject_index] + rng.normal(0, 0.018)
                if index == 2:
                    fraction += 0.15 if code == "M" else (-0.14 if code == "E" else 0)
                record[code] = round(float(np.clip(fraction, 0.2, 0.98)) * maximum, 1) if selected else np.nan
            if spec["kind"] == "inferred" and index == 76:
                record["E"] = np.nan
            records.append(record)
        yield spec, pd.DataFrame(records)


def import_frame(path):
    # The exported English workbook is the actual input to the original Excel reader.
    frame = read_excel_file(str(path))
    aliases = {**CORE_KEYS, **{code: chinese for _, code, _, chinese, _ in SUBJECTS}}
    frame = frame.rename(columns=aliases)
    if "选科组合" in frame:
        frame["选科组合"] = frame["选科组合"].map(lambda value: format_combo_string(Combo[str(value)]))
    return frame


def prepare_sources():
    init_directories()
    SOURCE_DIR.mkdir(parents=True, exist_ok=True)
    for spec, frame in source_frames():
        path = SOURCE_DIR / f'exam-{spec["id"]}.xlsx'
        if not path.exists():
            frame.to_excel(path, index=False, engine="openpyxl")


def ensure_seed():
    prepare_sources()
    destination = COHORTS_DATA_DIR / f"{COHORT}.sqlite"
    if destination.exists():
        with sqlite3.connect(destination) as connection:
            if connection.execute("SELECT COUNT(*) FROM exam_info").fetchone()[0] == len(SPECS):
                return
    staging_id = f"{COHORT}-building"
    staging = COHORTS_DATA_DIR / f"{staging_id}.sqlite"
    staging.unlink(missing_ok=True)
    init_cohort_database(staging_id, "Synthetic Class of 2028")
    try:
        with open_db(staging_id) as connection:
            for spec in SPECS:
                preprocess_and_save_data(import_frame(SOURCE_DIR / f'exam-{spec["id"]}.xlsx'), spec["name"], spec["date"], "Demo")
            connection.execute("UPDATE cohorts SET id = ?", (COHORT,))
            connection.commit()
        staging.replace(destination)
    finally:
        staging.unlink(missing_ok=True)


def leaf(title, field, width=90, **extra):
    return {"title": title, "field": field, "width": width, **extra}


def columns_for(subjects, info, stage):
    columns = [leaf("Name", "name", 155, frozen=True), leaf("Student ID", "student_number", 105)]
    if stage != "imported":
        columns.append(leaf("Class", "class_id", 85))
    if stage == "imported":
        if info["provided"]:
            columns.append(leaf("Combination", "subject_combination", 115))
    else:
        if info["selected"]:
            columns += [leaf("Combination", "subject_combination", 115), leaf("Combo source", "combo_source", 140)]
        if stage == "recognized":
            columns.append(leaf("Student match", "student_match", 150))
    for subject, code, name, _, _ in SUBJECTS:
        if subject not in subjects:
            continue
        children = [leaf("Raw", f"{subject.name.lower()}:original_score", 80 if stage == "calculated" else 110)]
        if stage == "calculated":
            if info["selected"] and code in "KBPG":
                children.append(leaf("Converted", f"{subject.name.lower()}:normalized_score", 120, cssClass="converted-cell"))
            children += [leaf("Class #", f"{subject.name.lower()}:class_rank", 90), leaf("Cohort #", f"{subject.name.lower()}:grade_rank", 95)]
        columns.append({"title": name, "headerTooltip": f"{code} · {name}", "columns": children})
    if stage == "calculated":
        total_names = {"total3": "CME total", "total4": "CME + F/H", "total6": "Six-subject total", "total9": "Nine-subject total"}
        for tag in info["totals"]:
            columns.append({"title": total_names.get(tag, "Total"), "columns": [leaf("Score", f"{tag}:total_score", 95), leaf("Class #", f"{tag}:class_rank", 90), leaf("Track #" if info["selected"] else "Cohort #", f"{tag}:grade_rank", 95)]})
    return columns


def build_samples():
    ensure_seed()
    result = {"meta": {"exams": [], "identity_example": [], "subjects": [{"key": subject.name.lower(), "code": code, "name": name} for subject, code, name, _, _ in SUBJECTS]}, "details": {}}
    previous = {}
    with open_db(COHORT) as connection:
        record_to_person = dict(connection.execute("SELECT id, person_id FROM student_records"))
        for spec in SPECS:
            path = SOURCE_DIR / f'exam-{spec["id"]}.xlsx'
            source = read_excel_file(str(path))
            internal = import_frame(path)
            recognized, _, selected, subjects, _, _, _ = parse_headers(internal)
            parsed = {row[("name", "")]: row for _, row in recognized.iterrows()}
            raw, info = read_exam_data_by_id(spec["id"])
            analyzed = raw.copy(deep=True)
            analyzed_info = info.model_copy(deep=True)
            analyze_data_for_trend(analyzed, analyzed_info)
            totals = [key for key in ["total3", "total4", "total6", "total9"] if (key, "total_score") in analyzed]
            flags = {"provided": "Subject combination" in source, "selected": selected, "totals": totals}
            source_by_name = source.set_index("Name").to_dict("index")
            rows = {stage: [] for stage in ["imported", "recognized", "calculated"]}
            changed_ids = changed_classes = matched = inferred = unresolved = 0
            for _, row in analyzed.iterrows():
                name = row[("name", "")]
                source_row = source_by_name[name]
                parsed_row = parsed[name]
                combo = Combo(int(parsed_row.get(("subject_combination", ""), 0)))
                record_id = int(row[("_student_record_id", "")])
                person_id = record_to_person[record_id]
                student_number = str(int(source_row["Student ID"]))
                class_id = int(row[("class_id", "")])
                found = name in previous
                matched += found
                changed_ids += found and previous[name]["number"] != student_number
                changed_classes += found and previous[name]["class_id"] != class_id
                if selected:
                    combo_source = "Provided" if flags["provided"] else ("Inferred" if combo != Combo.NONE else "Needs review")
                else:
                    combo_source = "Not applicable"
                inferred += combo_source == "Inferred"
                unresolved += combo_source == "Needs review"
                base = {"id": person_id, "name": name, "student_number": student_number, "class_id": class_id, "_needs_review": combo_source == "Needs review"}
                imported = {**base, "_needs_review": False, "subject_combination": source_row.get("Subject combination", "")}
                recognized_row = {**base, "subject_combination": combo.name if combo != Combo.NONE else "—", "combo_source": combo_source, "student_match": "Matched by name" if found else "New student"}
                calculated = dict(recognized_row)
                conversion = {}
                for subject, code, _, _, _ in SUBJECTS:
                    key = subject.name.lower()
                    original = number(source_row.get(code, np.nan))
                    imported[f"{key}:original_score"] = original
                    recognized_row[f"{key}:original_score"] = original
                    for statistic in ["original_score", "normalized_score", "class_rank", "grade_rank"]:
                        calculated[f"{key}:{statistic}"] = number(row.get((key, statistic), np.nan))
                    if selected and code in "KBPG" and original is not None:
                        percentile = float(raw[(key, "original_score")].rank(pct=True).loc[row.name] * 100)
                        conversion[key] = {"raw": original, "percentile": percentile, "converted": calculated[f"{key}:normalized_score"], "candidates": int(raw[(key, "original_score")].count())}
                for total in totals:
                    value = number(row[(total, "total_score")])
                    for statistic in ["total_score", "class_rank", "grade_rank"]:
                        calculated[f"{total}:{statistic}"] = number(row.get((total, statistic), np.nan)) if value is not None and not base["_needs_review"] else None
                calculated["_conversion"] = conversion
                rows["imported"].append(imported)
                rows["recognized"].append(recognized_row)
                rows["calculated"].append(calculated)
                if name == "Noah Lin" and spec["id"] in [2, 3]:
                    result["meta"]["identity_example"].append({"name": name, "person_id": person_id, "grade": spec["grade"], "number": student_number, "class_id": class_id, "combination": combo.name if combo else "Not selected"})
                previous[name] = {"number": student_number, "class_id": class_id}
            processing = {"students": len(source), "matched": matched, "new_students": len(source) - matched, "changed_numbers": changed_ids, "changed_classes": changed_classes, "inferred": inferred, "needs_review": unresolved, "provided": flags["provided"], "selected": selected, "source_columns": source.columns.tolist()}
            summary = {key: spec[key] for key in ["id", "name", "date", "grade", "type", "subjects", "description"]}
            summary["students"] = len(source)
            result["meta"]["exams"].append(summary)
            for stage in rows:
                payload = {"exam": summary, "stage": stage, "processing": processing, "columns": columns_for(subjects, flags, stage), "rows": rows[stage]}
                json.dumps(payload, allow_nan=False)
                result["details"][(spec["id"], stage)] = payload
    return result


def source_file(exam_id):
    return SOURCE_DIR / f"exam-{exam_id}.xlsx"


def make_report(sample):
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Results"
    columns = []
    for group in sample["columns"]:
        if "columns" in group:
            columns.extend((f'{group["title"]} / {child["title"]}', child["field"]) for child in group["columns"])
        else:
            columns.append((group["title"], group["field"]))
    sheet.append([title for title, _ in columns])
    for row in sample["rows"]:
        sheet.append([row.get(field) for _, field in columns])
    guide = workbook.create_sheet("Guide")
    for row in [["Open312 Grade Manager Demo", "Synthetic data only"], ["Exam", sample["exam"]["name"]], ["Grade", sample["exam"]["grade"]], ["Converted scores", "K/B/P/G use the project's percentile conversion only for selected-subject exams."], ["Total ranks", "Within each subject track for selected-subject exams; otherwise within the cohort."], ["Blank totals", "An absent score or unresolved subject combination is not replaced with zero."], ["Student identity", "Names match a stable student within the cohort. Class, number and subject choice are historical records."]] + [[code, name] for _, code, name, _, _ in SUBJECTS]:
        guide.append(row)
    for page in workbook:
        page.freeze_panes = "C2"
        page.auto_filter.ref = page.dimensions
        for cell in page[1]:
            cell.fill = PatternFill("solid", fgColor="E6E6E6")
            cell.font = Font(bold=True)
        for index, cells in enumerate(page.columns, 1):
            page.column_dimensions[get_column_letter(index)].width = min(32, max(12, max(len(str(cell.value or "")) for cell in cells) + 2))
        for row in page.iter_rows(min_row=2):
            for cell in row:
                cell.alignment = Alignment(vertical="top", wrap_text=True)
    guide.column_dimensions["B"].width = 90
    output = BytesIO()
    workbook.save(output)
    return output.getvalue()
