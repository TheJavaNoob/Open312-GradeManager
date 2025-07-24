"""
Instructions:
- Implement admin_api.py according to admin.py
- Define request models and use response models from auth_models.py
- Add _api suffix to function names to avoid naming conflicts
- Use auth.py for verification
- Use auth_api.py for session id extraction and requirement
- The service functions will raise different exceptions, handle them appropriately and set the correct HTTP status codes.
- Do not remove these instructions.
"""

import re
from urllib import response
from fastapi import APIRouter, Depends, HTTPException, Header, Cookie
from typing import List
from dataclasses import dataclass
from pydantic import BaseModel

from matplotlib.tri import TriAnalyzer

from models.auth_models import (
    UserData, UserRole, AddUserRequest,
    AddUserResponse, AdminSessionsResponse
)
from services.admin import (
    add_user, remove_user, get_all_users,
)
from services.students import add_cohort, remove_cohort
from services.auth import get_all_active_sessions, get_session_count, is_admin
from api.auth_api import require_session

admin_router = APIRouter(prefix="/admin", tags=["admin"])


def require_admin(authorization: str = Header(None), session_id: str = Cookie(None)) -> str:
    """Dependency to require admin role"""
    session_id_value = require_session(authorization, session_id)
    
    if not is_admin(session_id_value):
        raise HTTPException(status_code=403, detail="需要管理员权限")
    
    return session_id_value

@admin_router.post("/add_user", response_model=AddUserResponse)
async def add_user_api(request: AddUserRequest, session_id: str = Depends(require_admin)) -> AddUserResponse:
    """Add a new user (admin only)"""
    try:
        response = add_user(request.username, request.password, request.role)
    except ValueError as e:
        raise HTTPException(status_code=409, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"创建用户时发生错误")
    
    return response

@admin_router.delete("/users/{username}")
async def remove_user_api(username: str, session_id: str = Depends(require_admin)) -> dict:
    """Remove a user (admin only)"""
    try:
        remove_user(username)
        return {"message": f"用户 '{username}' 删除成功"}
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"删除用户时发生错误")

@admin_router.post("/get_users", response_model=List[UserData])
async def get_all_users_api(session_id: str = Depends(require_admin)) -> List[UserData]:
    """Get all users with passwords removed (admin only)"""
    try:
        users = get_all_users()
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取用户列表时发生错误")
    
    return users

@admin_router.get("/sessions", response_model=AdminSessionsResponse)
async def get_admin_sessions_api(session_id: str = Depends(require_admin)) -> AdminSessionsResponse:
    """Get all active sessions (admin only)"""
    return get_all_active_sessions()

@admin_router.get("/sessions/count")
async def get_session_count_api(session_id: str = Depends(require_admin)) -> dict:
    """Get number of active sessions (admin only)"""
    count = get_session_count()
    return {"count": count}

class AddCohortRequest(BaseModel):
    cohort_id: str
    cohort_name: str

@admin_router.post("/add_cohort")
async def add_cohort_api(request: AddCohortRequest,
                         session_id: str = Depends(require_admin)):
    """Add a new cohort (admin only)"""
    try:
        add_cohort(request.cohort_id, request.cohort_name)
        return {"message": "成功添加届次"}
    except ValueError as e:
        # Already exists or invalid input
        raise HTTPException(status_code=409, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail="创建届次时发生错误")

@admin_router.delete("/cohorts/{cohort_id}")
async def remove_cohort_api(cohort_id: str,
                            session_id: str = Depends(require_admin)) -> dict:
    """Remove a cohort (admin only)"""
    try:
        remove_cohort(cohort_id)
        return {"message": "届次删除成功"}
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail="删除届次时发生错误")