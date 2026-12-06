"""Adapt the original trend-page semantics to the demo's read-only exam snapshots."""
from statistics import mean

from demo.data import SUBJECTS

TOTALS = {
    "total3": ("CME total", "Chinese + Mathematics + English, using raw scores."),
    "total4": ("CME + F/H", "CME + the student's selected Physics or History score."),
    "total6": ("Six-subject total", "CME + Physics/History + two converted electives; maximum 750."),
    "total9": ("Nine-subject total", "All nine subjects, using raw scores; maximum 1,050."),
    "overall_rank": ("Overall total rank", "Each exam uses its six- or nine-subject total rank. Partial exams have no point."),
}


def build_catalog(samples):
    exams, students = [], {}
    for exam in samples["meta"]["exams"]:
        detail = samples["details"][(exam["id"], "calculated")]
        fields = [child["field"] for group in detail["columns"] for child in group.get("columns", [])]
        subjects = [subject.name.lower() for subject, *_ in SUBJECTS if f"{subject.name.lower()}:original_score" in fields]
        totals = [key for key in TOTALS if f"{key}:total_score" in fields]
        exams.append({**exam, "subject_keys": subjects, "totals": totals, "selected": detail["processing"]["selected"]})
        for row in detail["rows"]:
            student = students.setdefault(row["id"], {"id": row["id"], "name": row["name"], "history_numbers": []})
            student.update(class_id=row["class_id"], student_number=row["student_number"])
            if row["student_number"] not in student["history_numbers"]:
                student["history_numbers"].append(row["student_number"])
            if row["subject_combination"] != "—":
                student["combination"] = row["subject_combination"]
    student_list = sorted(students.values(), key=lambda student: student["id"])
    for student in student_list:
        student["label"] = f'{student["name"]} · {student["student_number"]} · {student.get("combination", "Not selected")}'
        student["history_numbers"] = " ".join(student["history_numbers"])
    # A common combination keeps the initial radar comparison easy to read.
    latest = samples["details"][(4, "calculated")]["rows"]
    anchor = next(row for row in latest if row["name"] == "Leo Chen")
    peers = [row for row in latest if row["subject_combination"] == anchor["subject_combination"] and row["id"] != anchor["id"]]
    peers.sort(key=lambda row: row["english:original_score"] - row["math:original_score"], reverse=True)
    profile_ids = [anchor["id"], peers[0]["id"], peers[-1]["id"]]
    metrics = [{"key": subject.name.lower(), "label": name, "rule": f"{name}: raw scores, except converted K/B/P/G scores in selected-subject exams."} for subject, _, name, _, _ in SUBJECTS]
    metrics += [{"key": key, "label": label, "rule": rule} for key, (label, rule) in TOTALS.items()]
    return {"students": student_list, "exams": exams, "metrics": metrics, "presets": [
        {"key": "totals", "label": "Compare totals", "students": [1, 2, 3], "exams": [3, 4], "metric": "total6", "statistic": "score", "chart": "line", "description": "Compare three students. Switch between CME, four-subject and six-subject totals, then try class or track ranks."},
        {"key": "types", "label": "Compare exam types", "students": [1, 2, 3], "exams": [1, 2, 3, 4, 5], "metric": "overall_rank", "statistic": "grade_rank", "chart": "line", "description": "Mix nine-subject, selected-subject and CME-only exams. Shared metrics adjust automatically; overall rank leaves the CME-only exam blank."},
        {"key": "profiles", "label": "Subject profiles", "students": profile_ids, "exams": [3, 4], "metric": "total6", "statistic": "grade_rank", "chart": "radar", "description": "Compare students with the same combination. Each spoke averages the valid results from the selected exams; try score and rank modes."},
    ]}


def available_metrics(exams):
    if not exams:
        return set()
    # Original filterSubjectSelect: intersect subjects and totals across the exams.
    available = set(exams[0]["subject_keys"] + exams[0]["totals"])
    for exam in exams[1:]:
        available &= set(exam["subject_keys"] + exam["totals"])
    if any(exam["selected"] for exam in exams) and any(not exam["selected"] for exam in exams):
        available.add("overall_rank")
    return available


def selected_score(row, exam, key):
    if key.startswith("total"):
        return row.get(f"{key}:total_score")
    converted = exam["selected"] and key in {"chemistry", "biology", "politics", "geography"}
    return row.get(f'{key}:{"normalized_score" if converted else "original_score"}')


def chart_data(samples, catalog, student_ids, exam_ids, metric, statistic, chart):
    student_ids = list(dict.fromkeys(student_ids))
    exam_ids = set(exam_ids)
    known = {student["id"]: student for student in catalog["students"]}
    exams = [exam for exam in catalog["exams"] if exam["id"] in exam_ids]
    if not set(student_ids) <= known.keys() or len(exams) != len(exam_ids):
        raise ValueError("Choose valid sample students and exams.")
    available = available_metrics(exams)
    if chart == "line" and metric not in available:
        raise ValueError("This metric is not shared by the selected exams.")
    if chart == "line" and metric == "overall_rank" and statistic == "score":
        raise ValueError("Overall total rank supports class or cohort/track ranks only.")
    snapshots = {exam["id"]: samples["details"][(exam["id"], "calculated")]["rows"] for exam in exams}
    indexed = {exam_id: {row["id"]: row for row in rows} for exam_id, rows in snapshots.items()}

    def point(exam, student_id, key):
        row = indexed[exam["id"]].get(student_id)
        if row is None:
            return {"value": None, "reason": "No student record"}
        if key == "overall_rank":
            key = next((total for total in ["total6", "total9"] if total in exam["totals"]), None)
        value = None if key is None else (selected_score(row, exam, key) if statistic == "score" else row.get(f"{key}:{statistic}"))
        track = "Physics" if row["subject_combination"].startswith("F") else "History" if row["subject_combination"].startswith("H") else None
        scope = f'Class {row["class_id"]}' if statistic == "class_rank" else f"{track} track" if exam["selected"] and key in {"total3", "total4", "total6"} and track else "Cohort"
        peers = snapshots[exam["id"]]
        if statistic == "class_rank":
            peers = [peer for peer in peers if peer["class_id"] == row["class_id"]]
        elif exam["selected"] and key in {"total3", "total4", "total6"} and track:
            peers = [peer for peer in peers if peer["subject_combination"].startswith("F" if track == "Physics" else "H")]
        field = f"{key}:{statistic}"
        # Count actual non-empty ranks, not the length of a boolean notna() series.
        population = sum(peer.get(field) is not None for peer in peers) if statistic != "score" and key else None
        reason = "No complete six-/nine-subject total" if key is None else "Missing, unselected or not tested" if value is None else None
        return {"value": value, "exam_id": exam["id"], "exam_name": exam["name"], "date": exam["date"], "class_id": row["class_id"], "student_number": row["student_number"], "combination": row["subject_combination"], "scope": scope, "population": population, "reason": reason}

    if chart == "line":
        series = [{"id": student_id, "name": known[student_id]["name"], "points": [point(exam, student_id, metric) for exam in exams]} for student_id in student_ids]
        return {"chart": chart, "metric": metric, "statistic": statistic, "labels": [exam["name"] for exam in exams], "exams": exams, "series": series}

    subjects, series = [], []
    for subject, code, name, _, maximum in SUBJECTS:
        key = subject.name.lower()
        # Original radar axes follow the students' actual historical choices,
        # rather than every empty column present in the imported workbook.
        expected = False
        for exam in exams:
            for student_id in student_ids:
                row = indexed[exam["id"]].get(student_id)
                if row and key in exam["subject_keys"] and (not exam["selected"] or subject.value <= 3 or code in row["subject_combination"] or row.get(f"{key}:original_score") is not None):
                    expected = True
        if expected:
            subjects.append({"key": key, "name": name, "maximum": maximum})
    # Average each spoke over valid results; an absent test never contributes zero.
    for student_id in student_ids:
        values, counts, evidence = [], [], []
        for subject in subjects:
            results = []
            points = []
            for exam in exams:
                if subject["key"] not in exam["subject_keys"]:
                    continue
                item = point(exam, student_id, subject["key"])
                value = item["value"]
                if value is None:
                    continue
                if statistic == "score":
                    value = value / subject["maximum"] * 100
                elif item["population"]:
                    value = (item["population"] - value) / item["population"] * 100
                else:
                    continue
                results.append(value)
                points.append(item)
            values.append(round(mean(results), 2) if results else None)
            counts.append(len(results))
            evidence.append(points)
        series.append({"id": student_id, "name": known[student_id]["name"], "values": values, "counts": counts, "evidence": evidence})
    return {"chart": chart, "statistic": statistic, "labels": [subject["name"] for subject in subjects], "subjects": subjects, "exams": exams, "series": series}
