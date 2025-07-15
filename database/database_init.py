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
import os
import uuid
from datetime import datetime
from models.auth_models import UserData, SessionData, UserRole
from services.auth import hash_password


def init_users_database():
    """Initialize the users database with required tables and default admin user."""
    
    # Ensure data directory exists
    data_dir = "data"
    if not os.path.exists(data_dir):
        os.makedirs(data_dir)
    
    db_path = os.path.join(data_dir, "users.sqlite")
    
    # Only create if database doesn't exist
    if os.path.exists(db_path):
        return
    
    # Create database connection
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    try:
        # Create users table based on UserData dataclass
        cursor.execute("""
            CREATE TABLE users (
                uuid TEXT PRIMARY KEY,
                username TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                password_salt TEXT NOT NULL,
                role TEXT NOT NULL CHECK (role IN ('user', 'admin')),
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        
        # Create default admin user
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
        print("Initialized users database with default admin user.")
        # Commit changes
        conn.commit()
        
    finally:
        conn.close()

"""
If the data/cohorts/<cohort_id>.sqlite does not exist, this function will create it.
"""
def init_cohort_database(cohort_id:str, cohort_name: str):
    """Initialize the cohort database with required tables."""
    
    # Ensure data directory exists
    data_dir = "data/cohorts"
    if not os.path.exists(data_dir):
        os.makedirs(data_dir)
    
    db_path = os.path.join(data_dir, f"{cohort_id}.sqlite")
    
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
        
        print(f"Initialized cohort database for {cohort_id}.")
        
        # Commit changes
        conn.commit()
        
    finally:
        conn.close()
    