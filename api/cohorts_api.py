from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import List

from services.cohorts import select_cohort, get_current_cohort, get_all_cohorts_dict
from models.cohort_models import Cohort, SelectCohortRequest, GetCurrentCohortRequest

cohorts_router = APIRouter(prefix="/cohorts", tags=["cohorts"])

@cohorts_router.post("/select")
async def select_cohort_api(request: SelectCohortRequest):
    """
    Assign a cohort to a user.
    """
    try:
        cohort_id = select_cohort(request.username, request.cohort_id)
        return {"message": f"Cohort {cohort_id} assigned to user {request.username}", "cohort_id": cohort_id}
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))

@cohorts_router.post("/current", response_model=Cohort)
async def get_current_cohort_api(request: GetCurrentCohortRequest):
    """
    Get the current cohort for a user.
    """
    try:
        cohort = get_current_cohort(request.username)
        return cohort
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))

@cohorts_router.post("/all", response_model=List[Cohort])
async def get_all_cohorts_api():
    """
    Get all available cohorts.
    """
    return get_all_cohorts_dict().values()
