from pydantic import BaseModel
from typing import Optional

class Cohort(BaseModel):
    id: str
    name: str

# Request Models
class AddCohortRequest(BaseModel):
    cohort_id: str
    cohort_name: str

class RemoveCohortRequest(BaseModel):
    cohort_id: str

class SelectCohortRequest(BaseModel):
    username: str
    cohort_id: str

class GetCurrentCohortRequest(BaseModel):
    username: str
    