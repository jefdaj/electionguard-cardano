from pydantic import BaseModel
from typing import Optional

class SummaryOut(BaseModel):
    summary: dict
