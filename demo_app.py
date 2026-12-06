import logging
import os
from hashlib import sha256
from contextlib import asynccontextmanager
from io import BytesIO
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import FileResponse, HTMLResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field

# Configure isolation before importing modules that cache their data paths.
demo_data_dir = Path(os.getenv("OPEN312_DEMO_DATA_DIR", "/tmp/open312-demo"))
if not demo_data_dir.is_absolute() or demo_data_dir.name != "open312-demo":
    raise RuntimeError("Demo 数据目录必须为独立的绝对路径，末级目录名为 open312-demo")
demo_data_dir = demo_data_dir.resolve()
if demo_data_dir.name != "open312-demo" or demo_data_dir.is_relative_to(Path(__file__).resolve().parent):
    raise RuntimeError("Demo 数据目录不能位于代码仓库内或指向其他环境")
os.environ["OPEN312_DATA_DIR"] = str(demo_data_dir)

from demo.data import build_catalog, create_report
from demo.samples import build_samples, make_report, source_file
from demo.analysis import build_catalog as build_analysis_catalog, chart_data
from services.directories import ROOT_DIR

if ROOT_DIR.resolve() != demo_data_dir:
    raise RuntimeError("Demo 必须在独立进程中启动，不能复用其他环境的路径模块")

assets = Path(__file__).resolve().parent / "demo" / "static"
# Content-based URLs keep returning visitors from mixing old scripts with new markup.
asset_version = sha256(b"".join((assets / name).read_bytes() for name in ["demo.js", "demo.css", "trends.js"])).hexdigest()[:12]
logger = logging.getLogger("open312.demo")


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.catalog = build_catalog()
    app.state.samples = build_samples()
    app.state.analysis = build_analysis_catalog(app.state.samples)
    logger.info("Demo ready: read-only exams and trend analysis")
    yield


# Production auth, upload, edit, and admin routers are never registered here.
app = FastAPI(title="Open312 Demo", lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
app.mount("/assets", StaticFiles(directory=assets), name="demo-assets")


@app.get("/")
def home():
    markup = (assets / "index.html").read_text(encoding="utf-8")
    return HTMLResponse(markup.replace("__DEMO_ASSET_VERSION__", asset_version), headers={"Cache-Control": "no-cache"})


@app.get("/health")
def health():
    return {"status": "healthy", "environment": "demo", "synthetic_data": True}


@app.get("/api/demo/catalog")
def catalog(request: Request):
    return request.app.state.catalog["meta"]


@app.get("/api/demo/samples")
def samples(request: Request):
    return request.app.state.samples["meta"]


class AnalysisRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    students: list[int] = Field(min_length=1, max_length=5)
    exams: list[int] = Field(min_length=1, max_length=50)
    metric: Literal["chinese", "math", "english", "physics", "chemistry", "biology", "history", "politics", "geography", "total3", "total4", "total6", "total9", "overall_rank"] = "total6"
    statistic: Literal["score", "class_rank", "grade_rank"] = "score"
    chart: Literal["line", "radar"] = "line"


@app.get("/api/demo/analysis/catalog")
def analysis_catalog(request: Request):
    return request.app.state.analysis


@app.post("/api/demo/analysis/chart")
def analysis_chart(request: Request, options: AnalysisRequest):
    try:
        return chart_data(request.app.state.samples, request.app.state.analysis, options.students, options.exams, options.metric, options.statistic, options.chart)
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))


def get_sample(request: Request, exam_id: int, stage: str):
    sample = request.app.state.samples["details"].get((exam_id, stage))
    if sample is None:
        raise HTTPException(status_code=404, detail="Sample exam not found.")
    return sample


@app.get("/api/demo/samples/{exam_id}")
def sample_details(request: Request, exam_id: int, stage: Literal["imported", "recognized", "calculated"] = "calculated"):
    return get_sample(request, exam_id, stage)


@app.get("/api/demo/samples/{exam_id}/source")
def sample_source(request: Request, exam_id: int):
    get_sample(request, exam_id, "imported")
    return FileResponse(source_file(exam_id), filename=f"Open312-sample-{exam_id}.xlsx", media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")


@app.get("/api/demo/samples/{exam_id}/report")
def sample_report(request: Request, exam_id: int):
    sample = get_sample(request, exam_id, "calculated")
    return StreamingResponse(BytesIO(make_report(sample)), media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", headers={"Content-Disposition": f'attachment; filename="Open312-{sample["exam"]["date"]}-results.xlsx"'})


def get_exam(request: Request, exam_id: int, mode: str):
    exam = request.app.state.catalog["exams"].get((exam_id, mode))
    if exam is None:
        raise HTTPException(status_code=404, detail="Sample exam not found.")
    return exam


@app.get("/api/demo/exams/{exam_id}")
def results(request: Request, exam_id: int, mode: Literal["converted", "raw"] = "converted"):
    return get_exam(request, exam_id, mode)


@app.get("/api/demo/trends")
def trends(
    request: Request,
    students: str = Query("1,2,3", max_length=60),
    subject: Literal["total", "chinese", "math", "english", "physics", "chemistry", "biology", "history", "politics", "geography"] = "total",
    metric: Literal["score", "rank"] = "score",
    mode: Literal["converted", "raw"] = "converted",
):
    try:
        student_ids = list(dict.fromkeys(int(value) for value in students.split(",")))
    except ValueError:
        raise HTTPException(status_code=400, detail="Choose valid sample students.")
    meta = request.app.state.catalog["meta"]
    known = {student["id"] for student in meta["students"]}
    if not 1 <= len(student_ids) <= 3 or not set(student_ids) <= known:
        raise HTTPException(status_code=400, detail="Choose between one and three sample students.")
    series = []
    for student_id in student_ids:
        values = []
        for exam in meta["exams"]:
            row = next(row for row in get_exam(request, exam["id"], mode)["rows"] if row["id"] == student_id)
            values.append(row["total" if metric == "score" else "rank"] if subject == "total" else row["scores" if metric == "score" else "ranks"][subject])
        student = next(student for student in meta["students"] if student["id"] == student_id)
        series.append({"id": student_id, "name": student["name"], "track": student["track"], "values": values})
    return {"series": series}


class ReportRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    exam_id: int
    mode: Literal["converted", "raw"] = "converted"
    include_summary: bool = True
    include_trends: bool = True


@app.post("/api/demo/report")
def report(request: Request, options: ReportRequest):
    exam = get_exam(request, options.exam_id, options.mode)
    # In-memory workbooks avoid shared filenames and cross-visitor overwrites.
    content = create_report(request.app.state.catalog, exam, options.include_summary, options.include_trends)
    return StreamingResponse(
        BytesIO(content),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="Open312-{exam["date"]}-{options.mode}.xlsx"'},
    )
