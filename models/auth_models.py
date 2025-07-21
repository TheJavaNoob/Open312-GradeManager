from typing import Optional, List
from enum import Enum
from datetime import datetime

from pydantic import BaseModel

# Data Models
class UserRole(Enum):
    """User role enumeration"""
    USER = "user"
    ADMIN = "admin"


class UserData(BaseModel):
    """User data structure - corresponds to users table
    
    uuid: str
    username: str
    password_hash: str
    password_salt: str
    role: UserRole
    created_at: datetime
    """
    uuid: str
    username: str  # unique
    password_hash: str
    password_salt: str
    role: UserRole  # user|admin
    created_at: datetime


class SessionData(BaseModel):
    """Session data structure for in-memory session storage
    
    session_id: str
    user_uuid: str
    username: str
    role: UserRole
    created_at: datetime
    expires_at: datetime
    last_activity: datetime
    """
    session_id: str
    user_uuid: str
    username: str
    role: UserRole
    created_at: datetime
    expires_at: datetime
    last_activity: datetime|None = None  
    cohort_id: Optional[str] = None  



# Request Models
class LoginRequest(BaseModel):
    """
    Fields:
        username: str
        password: str
    """
    username: str
    password: str
    
class AddUserRequest(BaseModel):
    """
    Fields:
        username: str
        password: str
        role: UserRole
    """
    username: str
    password: str
    role: UserRole = UserRole.USER

# Response Models
class LoginResponse(BaseModel):
    """
    Fields:
        session_id: str
        username: str
        role: str
        expires_at: str
    """
    session_id: str
    username: str
    role: str
    expires_at: str

class LogoutResponse(BaseModel):
    """
    message: str
    """
    message: str

class CurrentUserResponse(BaseModel):
    """
    Fields:
        username: str
        role: str
        user_uuid: str
        last_activity: str
    """
    username: str
    role: str
    user_uuid: str
    last_activity: str

class SessionVerificationResponse(BaseModel):
    """
    Fields:
        valid: bool
        error: Optional[str]
    """
    valid: bool
    error: Optional[str] = None

class SessionInfoResponse(BaseModel):
    """
    Fields:
        session_id: str
        username: str
        role: str
        created_at: str
        expires_at: str
        last_activity: str
    """
    session_id: str
    username: str
    role: str
    created_at: str
    expires_at: str
    last_activity: str

class AdminSessionsResponse(BaseModel):
    """
    Fields:
        sessions: List[SessionInfoResponse]
        session_count: int
    """
    sessions: List[SessionInfoResponse]
    session_count: int
    
class AddUserResponse(BaseModel):
    """
    Fields:
        user_uuid: str
    """
    user_uuid: str