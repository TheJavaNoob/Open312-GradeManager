import os
import sqlite3


_main_conn = None

def _get_users_db_connection():
    """Get database connection to users.sqlite"""
    db_path = os.path.join("data", "users.sqlite")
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
        if _main_conn is not None:
            raise RuntimeError("Database connection already open")
        
        print(f"Opening database connection for cohort ID: {self.cohort_id}")
        
        db_path = os.path.join("data", "cohorts", f"{self.cohort_id}.sqlite")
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