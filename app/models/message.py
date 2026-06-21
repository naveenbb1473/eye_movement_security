import datetime
from sqlalchemy import Column, Integer, String, DateTime, ForeignKey
from sqlalchemy.orm import relationship
from app.database import Base

class Message(Base):
    __tablename__ = "messages"

    id = Column(Integer, primary_key=True, index=True)
    sender_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    receiver_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    encrypted_message = Column(String, nullable=False)  # AES encrypted message text
    encrypted_aes_key = Column(String, nullable=False)  # JSON string containing AES key encrypted with receiver's & sender's RSA keys
    timestamp = Column(DateTime, default=datetime.datetime.utcnow)
    status = Column(String, default="sent")  # sent, delivered, read

    # Relationships
    sender = relationship("User", foreign_keys=[sender_id], back_populates="sent_messages")
    receiver = relationship("User", foreign_keys=[receiver_id], back_populates="received_messages")
