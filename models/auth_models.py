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

@dataclass
class RemoveUserRequest:
    username: str

# Response Models
@dataclass
class LoginResponse:
    success: bool
    session_id: Optional[str] = None
    username: Optional[str] = None
    role: Optional[str] = None
    expires_at: Optional[str] = None
    error: Optional[str] = None


@dataclass
class LogoutResponse:
    success: bool
    message: Optional[str] = None
    error: Optional[str] = None


@dataclass
class CurrentUserResponse:
    success: bool
    username: Optional[str] = None
    role: Optional[str] = None
    user_uuid: Optional[str] = None
    last_activity: Optional[str] = None
    error: Optional[str] = None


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
    success: bool
    sessions: Optional[List[SessionInfoResponse]] = None
    session_count: Optional[int] = None
    error: Optional[str] = None
    
@dataclass
class AddUserResponse:
    """Response model for add_user operation"""
    success: bool
    message: Optional[str] = None
    error: Optional[str] = None
    user_uuid: Optional[str] = None


@dataclass
class RemoveUserResponse:
    """Response model for remove_user operation"""
    success: bool
    message: Optional[str] = None
    error: Optional[str] = None