from dataclasses import dataclass
from typing import Optional, List
from enum import Enum
from datetime import datetime

# Data Models
class UserRole(Enum):
    """User role enumeration"""
    USER = "user"
    ADMIN = "admin"


@dataclass
class UserData:
    """User data structure - corresponds to users table"""
    uuid: str
    username: str  # unique
    password_hash: str
    password_salt: str
    role: UserRole  # user|admin
    created_at: Optional[datetime] = None #


@dataclass
class SessionData:
    """Session data structure for in-memory session storage"""
    session_id: str
    user_uuid: str
    username: str
    role: UserRole
    created_at: datetime
    expires_at: datetime
    last_activity: datetime



# Request Models
@dataclass
class LoginRequest:
    username: str
    password: str
    
@dataclass
class AddUserRequest:
    username: str
    password: str
    role: UserRole = UserRole.USER

# Response Models
@dataclass
class LoginResponse:
    session_id: str
    username: str
    role: str
    expires_at: str

@dataclass
class LogoutResponse:
    message: str

@dataclass
class CurrentUserResponse:
    username: str
    role: str
    user_uuid: str
    last_activity: str


@dataclass
class SessionVerificationResponse:
    valid: bool
    error: Optional[str] = None


@dataclass
class SessionInfoResponse:
    session_id: str
    username: str
    role: str
    created_at: str
    expires_at: str
    last_activity: str


@dataclass
class AdminSessionsResponse:
    sessions: List[SessionInfoResponse]
    session_count: int
    
@dataclass
class AddUserResponse:
    """Response model for add_user operation"""
    user_uuid: str