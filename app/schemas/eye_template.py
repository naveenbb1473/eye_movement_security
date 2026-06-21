from pydantic import BaseModel, Field
from typing import List

class EyeTemplateCreate(BaseModel):
    # e.g., ["LEFT", "RIGHT", "UP", "BLINK"]
    eye_sequence: List[str] = Field(..., min_length=4, max_length=4)

class EyeTemplateVerify(BaseModel):
    username: str
    eye_sequence: List[str] = Field(..., min_length=4, max_length=4)
