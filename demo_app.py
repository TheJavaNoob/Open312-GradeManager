import os
from pathlib import Path

from fastapi import Request
from fastapi.responses import HTMLResponse, JSONResponse


# Configure isolation before importing modules that cache their data paths.
demo_data_dir = Path(os.getenv("OPEN312_DEMO_DATA_DIR", "/tmp/open312-demo"))
if not demo_data_dir.is_absolute() or demo_data_dir.name != "open312-demo":
    raise RuntimeError("Demo 数据目录必须为独立的绝对路径，末级目录名为 open312-demo")
demo_data_dir = demo_data_dir.resolve()
if demo_data_dir.name != "open312-demo" or demo_data_dir.is_relative_to(Path(__file__).resolve().parent):
    raise RuntimeError("Demo 数据目录不能位于代码仓库内或指向其他环境")

os.environ["OPEN312_DATA_DIR"] = str(demo_data_dir)
os.environ["OPEN312_ROOT_PATH"] = "/"
os.environ["OPEN312_SECURE_COOKIE"] = "true"

from main import app


@app.middleware("http")
async def demo_setup_gate(request: Request, call_next):
    # Keep existing login and write APIs closed until the visitor demo is ready.
    if request.method in {"GET", "HEAD"} and request.url.path == "/health":
        return await call_next(request)
    if request.method in {"GET", "HEAD"} and request.url.path == "/":
        return HTMLResponse("""<!doctype html>
<html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Open312 Demo</title>
<style>body{font:18px/1.6 system-ui,sans-serif;max-width:680px;margin:12vh auto;padding:24px;color:#182536}h1{font-size:42px}p{color:#526174}</style>
<main><h1>Open312 Demo</h1>
<p>A grade management and analysis system for China's 3+1+2 subject selection model.</p>
<p>The interactive demo is being prepared. Please check back soon.</p></main></html>""")
    return JSONResponse(
        status_code=503,
        content={"detail": "The interactive demo is being prepared."},
        headers={"Retry-After": "3600"},
    )
