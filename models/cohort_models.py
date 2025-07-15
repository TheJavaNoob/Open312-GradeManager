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

# Request Models
class AddCohortRequest(BaseModel):
    """
    Fields:
        cohort_id: str
        cohort_name: str
    """
    cohort_id: str
    cohort_name: str

class RemoveCohortRequest(BaseModel):
    """
    Fields:
        cohort_id: str
    """
    cohort_id: str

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
