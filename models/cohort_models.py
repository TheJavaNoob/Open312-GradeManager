from pydantic import BaseModel
from typing import Optional

class Cohort(BaseModel):
    """
    Fields:
        id: str
        name: str
    """
    id: str
    name: str

class SelectCohortRequest(BaseModel):
    """
    Fields:
        cohort_id: str
    """
    cohort_id: str

class GetCurrentCohortRequest(BaseModel):
    """
    Fields:
        username: str
    """
    username: str
