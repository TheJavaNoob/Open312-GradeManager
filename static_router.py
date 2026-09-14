from fastapi import APIRouter, Request
from fastapi.templating import Jinja2Templates
from fastapi.responses import HTMLResponse, RedirectResponse
from typing import Optional
import os

from models.grades_models import Combo
from reports.data_formatting import format_combo_string
from services.admin import get_all_users_safe_json
from services.auth import get_current_cohort_id, get_user_by_session_id, verify_session
from services.students import get_all_cohorts, get_all_cohorts_as_json, get_all_students_formatted, get_classes, get_cohort_by_id
from services.exams import get_all_combos, get_all_exam_info, get_exam_info_by_id, get_formatted_exam_info_table
from services.trends import get_formatted_exam_trends_table

# Configure templates
templates = Jinja2Templates(directory="templates")

# Create router
router = APIRouter()

ROOT_PATH = os.getenv("OPEN312_ROOT_PATH", "/")

def get_session_id(request: Request) -> Optional[str]:
    authorization = request.headers.get("Authorization")
    session_id = request.cookies.get("session_id")
    
    # First try to get from Authorization header
    if authorization and authorization.startswith("Bearer "):
        return authorization[7:]  # Remove "Bearer " prefix
    
    # Fallback to cookie
    return session_id

def validate_auth_and_cohort(request: Request, require_cohort: bool = True):
    """
    Validate authentication and optionally cohort selection
    Args:
        request: FastAPI request object
        require_cohort: Whether to require a cohort selection
    Returns:
        Tuple of (session_id, cohort_id) if valid
        Otherwise a RedirectResponse to the login or cohort selection page
    """
    session_id = get_session_id(request)
    
    
    if not session_id or not verify_session(session_id):
        # No session ID found, redirect to login
        return RedirectResponse(url=ROOT_PATH + "login", status_code=302)
    
    # Check cohort selection if required
    cohort_id = None
    if require_cohort:
        try:
            cohort_id = get_current_cohort_id(session_id)
        except ValueError:
            # No cohort assigned, redirect to cohort selection
            return RedirectResponse(url="cohorts", status_code=302)
        
        if not cohort_id:
            return RedirectResponse(url="cohorts", status_code=302)
        
    cohort = get_cohort_by_id(cohort_id) if cohort_id else None
    
    try:
        user = get_user_by_session_id(session_id)
    except ValueError:
        return RedirectResponse(url="login", status_code=302)
    
    return session_id, user, cohort

@router.get("/", response_class=HTMLResponse)
async def root(request: Request):
    """Main application page with authentication and cohort checks"""
    auth_result = validate_auth_and_cohort(request)
    
    if isinstance(auth_result, RedirectResponse):
        return auth_result
    
    # User is authenticated and has cohort selected, redirect to exam list
    return RedirectResponse(url="exams", status_code=302)

@router.get("/login", response_class=HTMLResponse)
async def login_page(request: Request):
    """Login page"""
    return templates.TemplateResponse(request, "login.html", {"request": request, "hide_navbar": True})

@router.get("/cohorts", response_class=HTMLResponse)
async def cohort_selection_page(request: Request):
    """Cohort selection page"""
    auth_result = validate_auth_and_cohort(request, require_cohort=False)
    if isinstance(auth_result, RedirectResponse):
        return auth_result
    
    session_id, current_user, _ = auth_result

    return templates.TemplateResponse(request, "cohorts.html", {
        "request": request, 
        "current_user": current_user,
        "cohorts": get_all_cohorts()
    })

@router.get("/exams", response_class=HTMLResponse)
async def exam_list_page(request: Request):
    """Exam list page"""
    auth_result = validate_auth_and_cohort(request)
    
    if isinstance(auth_result, RedirectResponse):
        return auth_result

    session_id, current_user, cohort = auth_result
    
    if not cohort:
        return RedirectResponse(url="cohorts", status_code=302)
    
    return templates.TemplateResponse(request, "exams.html", {
        "request": request,
        "current_user": current_user,
        "current_cohort": cohort,
        "exams": get_formatted_exam_info_table(cohort.id)
    })

@router.get("/exams/{exam_id}", response_class=HTMLResponse)
async def exam_detail_page(request: Request, exam_id: int):
    """Exam detail/edit page"""
    auth_result = validate_auth_and_cohort(request)
    if isinstance(auth_result, RedirectResponse):
        return auth_result
    
    session_id, current_user, current_cohort = auth_result
    
    if not current_cohort:
        return RedirectResponse(url="cohorts", status_code=302)
    
    return templates.TemplateResponse(request, "exam_detail.html", {
        "request": request,
        "exam_id": exam_id,
        "current_user": current_user,
        "current_cohort": current_cohort
    })

@router.get("/add_exam", response_class=HTMLResponse)
async def exam_upload_page(request: Request):
    """Exam upload page"""
    auth_result = validate_auth_and_cohort(request)
    if isinstance(auth_result, RedirectResponse):
        return auth_result
    
    session_id, current_user, current_cohort = auth_result
    
    if not current_cohort:
        return RedirectResponse(url="cohorts", status_code=302)

    return templates.TemplateResponse(request, "add_exam.html", {
        "request": request,
        "current_user": current_user,
        "current_cohort": current_cohort
    })

@router.get("/export", response_class=HTMLResponse)
async def export_page(request: Request):
    """Export page"""
    auth_result = validate_auth_and_cohort(request)
    if isinstance(auth_result, RedirectResponse):
        return auth_result
    
    session_id, current_user, current_cohort = auth_result
    
    return templates.TemplateResponse(request, "export.html", {
        "request": request,
        "current_user": current_user,
        "current_cohort": current_cohort
    })

@router.get("/admin", response_class=HTMLResponse)
async def admin_page(request: Request):
    """Admin dashboard"""
    auth_result = validate_auth_and_cohort(request, require_cohort=False)
    if isinstance(auth_result, RedirectResponse):
        return auth_result
    
    session_id, current_user, current_cohort = auth_result
    
    if current_user.role != "admin":
        return RedirectResponse(url="", status_code=302)
    
    return templates.TemplateResponse(request, "admin.html", {
        "request": request,
        "current_user": current_user,
        "cohorts": get_all_cohorts_as_json(),
        "users": get_all_users_safe_json()
    })
    
@router.get("/view_exam", response_class=HTMLResponse)
async def view_exam_page(request: Request):
    """View exam details"""
    auth_result = validate_auth_and_cohort(request)
    if isinstance(auth_result, RedirectResponse):
        return auth_result
    
    session_id, current_user, current_cohort = auth_result
    exam_id = request.query_params.get("id")
    
    if not exam_id:
        return RedirectResponse(url="exams", status_code=302)

    if not current_cohort:
        return RedirectResponse(url="cohorts", status_code=302)
    
    try:
        exam_info = get_exam_info_by_id(current_cohort.id, int(exam_id))
        return templates.TemplateResponse(request, "view_exam.html", {
            "request": request,
            "current_user": current_user,
            "current_cohort": current_cohort,
            "exam_info": exam_info,
            "combos": get_all_combos(),
            "classes": get_classes(current_cohort.id)
        })
    except Exception as e:
        return templates.TemplateResponse(request, "error.html", {
            "request": request,
            "error_message": str(e)
        })

@router.get("/export_exam", response_class=HTMLResponse)
async def export_exam_page(request: Request):
    """Export exam data"""
    auth_result = validate_auth_and_cohort(request)
    if isinstance(auth_result, RedirectResponse):
        return auth_result
    
    session_id, current_user, current_cohort = auth_result
    
    if not current_cohort:
        return RedirectResponse(url="cohorts", status_code=302)
    
    try:
        return templates.TemplateResponse(request, "export_exam.html", {
            "request": request,
            "current_user": current_user,
            "current_cohort": current_cohort,
            "exam_infos": get_all_exam_info(current_cohort.id),
            "classes": get_classes(current_cohort.id)
        })
    except Exception as e:
        return templates.TemplateResponse(request, "error.html", {
            "request": request,
            "error_message": str(e)
        })

@router.get("/trends", response_class=HTMLResponse)
async def trends_page(request: Request):
    """Trends analysis page"""
    auth_result = validate_auth_and_cohort(request)
    if isinstance(auth_result, RedirectResponse):
        return auth_result
    
    session_id, current_user, current_cohort = auth_result
    
    if not current_cohort:
        return RedirectResponse(url="cohorts", status_code=302)

    return templates.TemplateResponse(request, "trends.html", {
        "request": request,
        "current_user": current_user,
        "current_cohort": current_cohort,
        "exam_infos": get_formatted_exam_trends_table(current_cohort.id),
        "classes": get_classes(current_cohort.id),
        "students": get_all_students_formatted(current_cohort.id)
    })
