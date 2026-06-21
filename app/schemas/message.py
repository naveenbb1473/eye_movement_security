import datetime
from pydantic import BaseModel, Field

class MessageBase(BaseModel):
    receiver_id: int
    encrypted_message: str
    encrypted_aes_key: str  # JSON-stringified key mapping e.g. {"sender": "...", "recipient": "..."}

class MessageCreate(MessageBase):
    pass

class MessageResponse(BaseModel):
    id: int
    sender_id: int
    receiver_id: int
    encrypted_message: str
    encrypted_aes_key: str
    timestamp: datetime.datetime
    status: str  # sent, delivered, read

    class Config:
        from_attributes = True

class MessageStatusUpdate(BaseModel):
    message_id: int
    status: str
