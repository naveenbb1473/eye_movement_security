from pydantic import BaseModel, Field
from typing import List

class LoginPhase1Request(BaseModel):
    username: str = Field(..., min_length=3, max_length=50)
    password: str = Field(..., min_length=8)

class LoginPhase1Response(BaseModel):
    status: str = "pending_eye_auth"
    temp_token: str

class LoginPhase2Request(BaseModel):
    temp_token: str
    eye_sequence: List[str] = Field(..., min_length=4, max_length=4)

class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"
    username: str

class TokenData(BaseModel):
    user_id: int
    username: str
    scope: str  # "full" or "eye_auth_pending"
