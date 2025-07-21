from dataclasses import dataclass
from typing import Optional, List
from fastapi import APIRouter, HTTPException, Depends, Header, Cookie, Response
from datetime import datetime

from models.auth_models import (
    LoginRequest,
    LoginResponse,
    LogoutResponse,
    CurrentUserResponse,
    SessionVerificationResponse,
    AdminSessionsResponse,
    SessionInfoResponse
)

from services.auth import (
    get_current_cohort_id,
    login,
    logout,
    get_user_by_session_id,
    verify_session,
    get_all_active_sessions,
    is_admin,
    get_session_count,
)


# Create router
auth_router = APIRouter(prefix="/auth", tags=["authentication"])

# Helper function to extract session ID from Authorization header or cookies
def get_session_id(authorization: str = Header(None), 
                   session_id: str = Cookie(None)) -> Optional[str]:
    """Extract session ID from Authorization header or cookies"""
    # First try to get from Authorization header
    if authorization and authorization.startswith("Bearer "):
        return authorization[7:]  # Remove "Bearer " prefix
    
    # Fallback to cookie
    if session_id:
        return session_id
    
    return None

# Dependency to require valid session
def require_session(authorization: str = Header(None), 
                    session_id: str = Cookie(None)) -> str:
    """Dependency to require valid session"""
    session_id_value = get_session_id(authorization, session_id)
    if not session_id_value:
        raise HTTPException(status_code=401, detail="未登录或会话已过期")
    
    if not verify_session(session_id_value):
        raise HTTPException(status_code=401, detail="无效或过期的会话")
    
    return session_id_value

def require_cohort(session_id: str = Depends(require_session)) -> str:
    """Dependency to require valid cohort selection"""
    
    try:
        cohort_id = get_current_cohort_id(session_id)
        if not cohort_id:
            raise HTTPException(status_code=403, detail="未选择届次")
        return cohort_id
    except ValueError as e:
        raise HTTPException(status_code=403, detail=str(e))


# API Endpoints
@auth_router.post("/login", response_model=LoginResponse)
async def login_api(request: LoginRequest, response: Response) -> LoginResponse:
    """Authenticate user and create session"""
    try:
        result = login(request.username, request.password)
        # Set session cookie if login successful
        response.set_cookie(
            key="session_id",
            value=result.session_id,
            httponly=True,
            secure=False,
            samesite="lax",
            max_age= 3600 * 24,
            path="/"
        )
        return result
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        import traceback
        traceback.print_exc()
        print(f"Login error: {e}")
        raise HTTPException(status_code=500, detail=f"登录时发生错误")


@auth_router.post("/logout", 
                  response_model=LogoutResponse)
async def logout_api(response: Response, session_id: str = Depends(require_session)) -> LogoutResponse:
    """Logout user and remove session"""
    try:
        result = logout(session_id)
        
        # Clear session cookie
        response.delete_cookie(key="session_id")
        
        return result
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"登出时发生错误")


@auth_router.get("/me", response_model=CurrentUserResponse)
async def get_current_user_api(session_id: str = Depends(require_session)) -> CurrentUserResponse:
    """Get current user information"""
    try:
        result = get_user_by_session_id(session_id)
        return result
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取用户信息时发生错误")


@auth_router.get("/verify", response_model=SessionVerificationResponse)
async def verify_session_api(authorization: str = Header(None), session_id: str = Cookie(None)) -> SessionVerificationResponse:
    """Verify if session is valid"""
    session_id_value = get_session_id(authorization, session_id)
    
    if not session_id_value:
        return SessionVerificationResponse(valid=False, error="缺少会话ID")
    
    is_valid = verify_session(session_id_value)
    
    return SessionVerificationResponse(
        valid=is_valid,
        error=None if is_valid else "无效或过期的会话"
    )

