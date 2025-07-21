"""
Instructions:
- Implement auth.py according to the design document.
- Define all user-related dataframes here.
- Admin operations are NOT written here.
- Call database/database_reading.py for reading data (not yet implemented).
- Do not remove these instructions.
"""
import hashlib
import uuid
from datetime import datetime, timedelta
from typing import Optional, List, Dict, Any
from dataclasses import dataclass
from enum import Enum

# Import dataclass models
from database.database_writing import erase_expired_sessions, erase_session_by_id, write_or_overwrite_session
from models.auth_models import (
    UserData, SessionData, UserRole,
    LoginResponse, LogoutResponse, CurrentUserResponse,
    SessionVerificationResponse, SessionInfoResponse, AdminSessionsResponse
)

from database.database_reading import get_user_data_by_username, read_all_sessions, read_all_user_data
from models.cohort_models import Cohort

# Global session storage - sessions = []
sessions: Dict[str, SessionData] = {}

# Session configuration
SESSION_TIMEOUT_MINUTES = 1440 # 24 hours


def _generate_session_id() -> str:
    """Generate a unique session ID"""
    return str(uuid.uuid4())


def hash_password(password: str, salt: str) -> str:
    """Hash password with salt using PBKDF2"""
    return hashlib.pbkdf2_hmac('sha256', password.encode(), salt.encode(), 100000).hex()


def _verify_password(password: str, stored_hash: str, salt: str) -> bool:
    """Verify password against stored hash"""
    return hash_password(password, salt) == stored_hash


def _is_session_expired(session: SessionData) -> bool:
    """Check if session is expired"""
    return datetime.now() > session.expires_at


def _cleanup_expired_sessions():
    """Remove expired sessions from memory"""
    global sessions
    current_time = datetime.now()
    expired_sessions = [
        session_id for session_id, session in sessions.items()
        if current_time > session.expires_at
    ]
    for session_id in expired_sessions:
        del sessions[session_id]
    
    erase_expired_sessions()


def _verify_session_token(session_id: str) -> bool:
    """
    Verify session token - core session verification function
    Returns success status
    """
    if not session_id or session_id not in sessions:
        return False
    
    session = sessions[session_id]
    if _is_session_expired(session):
        del sessions[session_id]
        return False
    
    # Update last activity
    session.last_activity = datetime.now()
    return True

def login(username: str, password: str) -> LoginResponse:
    """
    Authenticate user and create session
    
    Args:
        username: User's username
        password: User's password
        
    Returns:
        LoginResponse dataclass containing session_id, username, role, and expires_at
    """
    global sessions
    
    # Clean up expired sessions
    _cleanup_expired_sessions()
    
    # Get user data from database
    user_data = get_user_data_by_username(username)
    
    if not user_data:
        raise ValueError("用户名或密码无效")
    
    # Verify password
    if not _verify_password(password, user_data.password_hash, user_data.password_salt):
        raise ValueError("用户名或密码无效")
    
    # Create new session
    session_id = _generate_session_id()
    current_time = datetime.now()
    expires_at = current_time + timedelta(minutes=SESSION_TIMEOUT_MINUTES)
    
    session_data = SessionData(
        session_id=session_id,
        user_uuid=user_data.uuid,
        username=user_data.username,
        role=user_data.role,
        created_at=current_time,
        expires_at=expires_at,
        last_activity=current_time
    )
    
    sessions[session_id] = session_data

    write_or_overwrite_session(session_data)

    return LoginResponse(
        session_id=session_id,
        username=user_data.username,
        role=user_data.role.value,
        expires_at=expires_at.isoformat()
    )

def logout(session_id: str) -> LogoutResponse:
    """
    Logout user and remove session
    
    Args:
        session_id: Session ID to logout
        
    Returns:
        LogoutResponse dataclass containing message
    """
    global sessions
    
    if session_id in sessions:
        del sessions[session_id]
        erase_session_by_id(session_id)
        
        return LogoutResponse(message="成功登出")
    else:
        return LogoutResponse(message="会话不存在，已经登出")

def get_user_by_session_id(session_id: str) -> CurrentUserResponse:
    if not _verify_session_token(session_id):
        raise ValueError("无效或过期的会话")
    
    session = sessions[session_id]
    
    return CurrentUserResponse(
        username=session.username,
        role=session.role.value,
        user_uuid=session.user_uuid,
        last_activity=session.last_activity.isoformat() if session.last_activity else "",
    )
        

def verify_session(session_id: str) -> bool:
    """
    Verify if session is valid and not expired
    
    Args:
        session_id: Session ID to verify
        
    Returns:
        Boolean indicating if session is valid
    """
    return _verify_session_token(session_id)


def get_session_info(session_id: str) -> Optional[SessionData]:
    """
    Get session information for internal use
    
    Args:
        session_id: Session ID
        
    Returns:
        SessionData object or None if not found/expired
    """
    if not _verify_session_token(session_id):
        return None
    
    return sessions.get(session_id)


def get_all_active_sessions() -> AdminSessionsResponse:
    """
    Get all active sessions (for debugging/admin purposes)
    
    Returns:
        AdminSessionsResponse dataclass with list of active sessions
    """
    _cleanup_expired_sessions()
    session_list = []
    
    for session in sessions.values():
        session_info = SessionInfoResponse(
            session_id=session.session_id,
            username=session.username,
            role=session.role.value,
            created_at=session.created_at.isoformat(),
            expires_at=session.expires_at.isoformat(),
            last_activity=session.last_activity.isoformat() if session.last_activity else ""
        )
        session_list.append(session_info)
    
    return AdminSessionsResponse(
        sessions=session_list,
        session_count=len(session_list)
    )
        

def get_user_role(session_id: str) -> Optional[UserRole]:
    """
    Get user role from session
    
    Args:
        session_id: Session ID
        
    Returns:
        UserRole or None if session invalid
    """
    if not _verify_session_token(session_id):
        return None
    
    session = sessions.get(session_id)
    return session.role if session else None


def is_admin(session_id: str) -> bool:
    """
    Check if user is admin
    
    Args:
        session_id: Session ID
        
    Returns:
        Boolean indicating if user is admin
    """
    role = get_user_role(session_id)
    return role == UserRole.ADMIN if role else False


def get_session_count() -> int:
    """
    Get number of active sessions
    
    Returns:
        Number of active sessions
    """
    _cleanup_expired_sessions()
    return len(sessions)

def init_sessions() -> None:
    global sessions
    session_data = read_all_sessions()
    sessions = {session.session_id: session for session in session_data}
    
def get_current_cohort_id(session_id: str) -> Optional[str]:
    if not _verify_session_token(session_id):
        return None
    
    session = sessions.get(session_id)
    return session.cohort_id if session else None

def select_cohort(session_id: str, cohort_id: str) -> None:
    if not _verify_session_token(session_id):
        raise ValueError("无效或过期的会话")
    
    session = sessions[session_id]
    session.cohort_id = cohort_id
    session.last_activity = datetime.now()
    
    # Update session in memory and database
    sessions[session_id] = session
    write_or_overwrite_session(session)