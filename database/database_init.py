"""
Instructions:
- Write init_users_database() to initialize the users database according to the design document.
- Use SQLite for the database, it should be stored under data/users.sqlite.
- Only create the file and initialize the database if it does not exist.
- Use the UserData dataclasses from models/auth_models.py.
- Add a default admin user with username "admin" and password "password" when initializing.
- Use service/auth/_hash_password function to hash the password.
- Leave space for other database initialization code that may be added later.
- Do not remove these instructions.
"""
import sqlite3
import pathlib
import os
import uuid
from datetime import datetime
from models.auth_models import UserRole
from services.auth import hash_password

DATA_PATH = os.getenv("OPEN312_DATA_DIR", "data/")
COHORTS_DATA_DIR = os.path.join(DATA_PATH, "cohorts")

def init_users_database():
    """Initialize the users database with required tables and default admin user."""

    # Ensure data directory exists
    if not os.path.exists(DATA_PATH):
        os.makedirs(DATA_PATH)
    
    db_path = os.path.join(DATA_PATH, "users.sqlite")
    
    # Create database connection
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    try:
        # Create users table based on UserData dataclass
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS users (
                uuid TEXT PRIMARY KEY,
                username TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                password_salt TEXT NOT NULL,
                role TEXT NOT NULL CHECK (role IN ('user', 'admin')),
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        
        # Create sessions table based on SessionData dataclass
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS sessions (
                session_id TEXT PRIMARY KEY,
                user_uuid TEXT NOT NULL,
                username TEXT NOT NULL,
                role TEXT NOT NULL CHECK (role IN ('user', 'admin')),
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                expires_at TIMESTAMP NOT NULL,
                cohort_id TEXT,
                FOREIGN KEY (user_uuid) REFERENCES users(uuid)
            )
        """)
        
        # Create default admin user if table is empty
        cursor.execute("SELECT COUNT(*) FROM users")
        user_count = cursor.fetchone()[0]
        if user_count != 0:
            conn.commit()
            return  # Users already exist, skip admin creation
        
        admin_uuid = str(uuid.uuid4())
        # Generate a unique salt for the admin user
        password_salt = str(uuid.uuid4())
        password_hash = hash_password("password", password_salt)
        
        cursor.execute("""
            INSERT INTO users (uuid, username, password_hash, password_salt, role, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (
            admin_uuid,
            "admin",
            password_hash,
            password_salt,
            UserRole.ADMIN.value,
            datetime.now()
        ))
        # Commit changes
        conn.commit()
        
    finally:
        conn.close()

"""
If the OPEN312_DATA_PATH/cohorts/<cohort_id>.sqlite does not exist, this function will create it.
"""
def init_cohort_database(cohort_id:str, cohort_name: str):
    """Initialize the cohort database with required tables."""
    
    if not os.path.exists(COHORTS_DATA_DIR):
        os.makedirs(COHORTS_DATA_DIR)
    
    db_path = os.path.join(COHORTS_DATA_DIR, f"{cohort_id}.sqlite")
    
    # Only create if database doesn't exist
    if os.path.exists(db_path):
        return
    
    # Create database connection
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    try:
        # Create cohorts table (example structure)
        cursor.execute("""
            CREATE TABLE cohorts (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL
            )
        """)
        
        # Insert initial cohort data
        cursor.execute("""
            INSERT INTO cohorts (id, name)
            VALUES (?, ?)
        """, (cohort_id, cohort_name))
        
        # Initialize exam_info table
        cursor.execute("""
            CREATE TABLE exam_info (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                exam_date TEXT NOT NULL,
                grade_level INTEGER NOT NULL CHECK (grade_level BETWEEN 1 AND 6),
                has_subject_selection BOOLEAN NOT NULL,
                creator TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
        """)
        
        # Initialize exam_subjects table
        cursor.execute("""
            CREATE TABLE exam_subjects (
                exam_id INTEGER NOT NULL,
                subject_id INTEGER NOT NULL,
                PRIMARY KEY (exam_id, subject_id),
                FOREIGN KEY (exam_id) REFERENCES exam_info(id)
            )
        """)
        
        # Initialize student_records table
        cursor.execute("""
            CREATE TABLE student_records (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                person_id INTEGER NOT NULL,
                class_id INTEGER NOT NULL CHECK (class_id BETWEEN 1 AND 99),
                student_number INTEGER NOT NULL CHECK (student_number BETWEEN 1 AND 99),
                name TEXT NOT NULL,
                subject_combination INTEGER DEFAULT 0,
                grade_level INTEGER NOT NULL CHECK (grade_level BETWEEN 1 AND 6),
                created_at TEXT NOT NULL
            )
        """)
        
        # Initialize persons table
        cursor.execute("""
            CREATE TABLE persons (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT UNIQUE NOT NULL,
                latest_record_id INTEGER NOT NULL,
                FOREIGN KEY (latest_record_id) REFERENCES student_records(id)
            )
        """)
        
        # Initialize grade_records table
        cursor.execute("""
            CREATE TABLE grade_records (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                exam_id INTEGER NOT NULL,
                student_record_id INTEGER NOT NULL,
                subject_id INTEGER NOT NULL,
                score DECIMAL(4, 1) NOT NULL,
                FOREIGN KEY (exam_id) REFERENCES exam_info(id),
                FOREIGN KEY (student_record_id) REFERENCES student_records(id)
            )
        """)
        
        # Initialize classes table
        cursor.execute("""
            CREATE TABLE classes (
                id INTEGER PRIMARY KEY,
                name TEXT NOT NULL
            )
        """)
        
        # Initialize statistic_records table
        cursor.execute("""
            CREATE TABLE statistic_records (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                exam_id INTEGER NOT NULL,
                student_id INTEGER NOT NULL,
                score_type_id INTEGER NOT NULL,
                statistic_type_id INTEGER NOT NULL,
                value DECIMAL(7, 2) NOT NULL,
                FOREIGN KEY (exam_id) REFERENCES exam_info(id)
            )
        """)
        
        # Commit changes
        conn.commit()
        
    finally:
        conn.close()
