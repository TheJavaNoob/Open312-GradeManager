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
    """User data structure - corresponds to users table"""
    uuid: str
    username: str  # unique
    password_hash: str
    password_salt: str
    role: UserRole  # user|admin
    created_at: datetime


class SessionData(BaseModel):
    """Session data structure for in-memory session storage"""
    session_id: str
    user_uuid: str
    username: str
    role: UserRole
    created_at: datetime
    expires_at: datetime
    last_activity: datetime



# Request Models
class LoginRequest(BaseModel):
    username: str
    password: str
    
class AddUserRequest(BaseModel):
    username: str
    password: str
    role: UserRole = UserRole.USER

# Response Models
class LoginResponse(BaseModel):
    session_id: str
    username: str
    role: str
    expires_at: str

class LogoutResponse(BaseModel):
    message: str

class CurrentUserResponse(BaseModel):
    username: str
    role: str
    user_uuid: str
    last_activity: str

class SessionVerificationResponse(BaseModel):
    valid: bool
    error: Optional[str] = None

class SessionInfoResponse(BaseModel):
    session_id: str
    username: str
    role: str
    created_at: str
    expires_at: str
    last_activity: str

class AdminSessionsResponse(BaseModel):
    sessions: List[SessionInfoResponse]
    session_count: int
    
class AddUserResponse(BaseModel):
    """Response model for add_user operation"""
    user_uuid: str