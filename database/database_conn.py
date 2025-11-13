import os
from pathlib import Path
import sqlite3
import time
_main_conn = None

DATA_DIR = os.getenv("OPEN312_DATA_DIR", "data/")
COHORTS_DATA_DIR = Path(DATA_DIR) / "cohorts"

def _get_users_db_connection():
    """Get database connection to users.sqlite"""
    db_path = Path(DATA_DIR) / "users.sqlite"
    return sqlite3.connect(db_path)

def _get_cohort_db_connection():
    """Get database connection to a specific cohort's database"""
    if not _main_conn:
        raise RuntimeError("数据库连接未打开")
    
    return _main_conn

class DatabaseConnection:
    """Context manager for main database connection"""
    def __init__(self, cohort_id: str):
        self.cohort_id = cohort_id
        self.conn = None
        
    def __enter__(self):
        global _main_conn
        # Wait for the previous connection to close with 5-second timeout, after which it will raise an error
        timeout = 5 * 1000  # 5 seconds in milliseconds
        while _main_conn is not None:
            if timeout <= 0:
                raise RuntimeError("数据库连接超时，请稍后再试")
            timeout -= 100
            time.sleep(0.1)

        db_path = COHORTS_DATA_DIR / f"{self.cohort_id}.sqlite"
        self.conn = sqlite3.connect(db_path)
        _main_conn = self.conn
        return self.conn
        
    def __exit__(self, exc_type, exc_val, exc_tb):
        global _main_conn
        if self.conn:
            self.conn.close()
            _main_conn = None

def open_db(cohort_id: str) -> DatabaseConnection:
    """Open the database connection - returns context manager"""
    return DatabaseConnection(cohort_id)

def close_db() -> None:
    """Close the database connection"""
    global _main_conn
    if _main_conn:
        _main_conn.close()
        _main_conn = None