from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel
from typing import List

from services.students import get_all_cohorts
from services.auth import get_current_cohort_id, get_user_by_session_id, select_cohort
from models.cohort_models import Cohort, SelectCohortRequest
from api.auth_api import require_session

cohorts_router = APIRouter(prefix="/cohorts", tags=["cohorts"])

@cohorts_router.post("/select")
async def select_cohort_api(request: SelectCohortRequest, 
                            session_id: str = Depends(require_session)):
    try:
        cohort_id = select_cohort(session_id, request.cohort_id)
        return {"message": f"已选择届次: {cohort_id}"}
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))

@cohorts_router.get("/current", response_model=Cohort)
async def get_current_cohort_api(session_id: str = Depends(require_session)):
    try:
        cohort = get_current_cohort_id(session_id)
        return cohort
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))

@cohorts_router.get("/all", response_model=List[Cohort])
async def get_all_cohorts_api(session_id: str = Depends(require_session)):
    return get_all_cohorts()
