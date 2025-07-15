from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel
from typing import List

from services.cohorts import select_cohort, get_current_cohort, get_all_cohorts_dict
from services.auth import get_current_user
from models.cohort_models import Cohort, SelectCohortRequest
from api.auth_api import require_session

cohorts_router = APIRouter(prefix="/cohorts", tags=["cohorts"])

@cohorts_router.post("/select")
async def select_cohort_api(request: SelectCohortRequest, session_id: str = Depends(require_session)):
    """
    Assign a cohort to a user.
    """
    try:
        # Get username from session instead of request
        current_user = get_current_user(session_id)
        cohort_id = select_cohort(current_user.username, request.cohort_id)
        return {"message": f"Cohort {cohort_id} assigned to user {current_user.username}", "cohort_id": cohort_id}
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))

@cohorts_router.get("/current", response_model=Cohort)
async def get_current_cohort_api(session_id: str = Depends(require_session)):
    """
    Get the current cohort for a user.
    """
    try:
        # Get username from session instead of request
        current_user = get_current_user(session_id)
        cohort = get_current_cohort(current_user.username)
        return cohort
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))

@cohorts_router.get("/all", response_model=List[Cohort])
async def get_all_cohorts_api(session_id: str = Depends(require_session)):
    """
    Get all available cohorts.
    """
    return list(get_all_cohorts_dict().values())
