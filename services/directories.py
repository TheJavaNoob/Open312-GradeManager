"""
Directory paths and file related functions
Always use pathlib for path manipulations
"""
import os
from pathlib import Path

ROOT_DIR = Path(os.getenv("OPEN312_DATA_DIR", ""))
DATA_DIR = ROOT_DIR / "data"
COHORTS_DATA_DIR = DATA_DIR / "cohorts"
UPLOADS_DIR = ROOT_DIR / "uploads"
EXPORTS_DIR = ROOT_DIR / "exports"

def init_directories() -> None:
    """Initialize necessary directories"""
    UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
    EXPORTS_DIR.mkdir(parents=True, exist_ok=True)
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    COHORTS_DATA_DIR.mkdir(parents=True, exist_ok=True)