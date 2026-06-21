import datetime
from pydantic import BaseModel, EmailStr, Field

class UserBase(BaseModel):
    username: str = Field(..., min_length=3, max_length=50, pattern=r"^[a-zA-Z0-9_-]+$")
    email: EmailStr

class UserCreate(UserBase):
    password: str = Field(..., min_length=8)
    public_key: str = Field(..., description="RSA Public Key (PEM or Base64 format)")

class UserResponse(UserBase):
    id: int
    created_at: datetime.datetime

    class Config:
        from_attributes = True

class UserPublicKeyResponse(BaseModel):
    username: str
    public_key: str
