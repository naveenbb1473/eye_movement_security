from fastapi import APIRouter, Depends, HTTPException, WebSocket, WebSocketDisconnect, Query
from sqlalchemy.orm import Session
from sqlalchemy import or_
from app.database import get_db
from app.models.user import User
from app.models.message import Message
from app.schemas.message import MessageResponse
from app.services.auth_service import get_current_user, decode_token, verify_token_scope
from app.websocket.connection_manager import manager
from typing import List
import json
import datetime

router = APIRouter(prefix="/api/chat", tags=["Chat"])

@router.get("/history/{contact_id}", response_model=List[MessageResponse])
def get_chat_history(
    contact_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Retrieve message history between the logged-in user and a contact."""
    # Check if contact exists
    contact = db.query(User).filter(User.id == contact_id).first()
    if not contact:
        raise HTTPException(status_code=404, detail="Contact not found")
        
    messages = (
        db.query(Message)
        .filter(
            or_(
                (Message.sender_id == current_user.id) & (Message.receiver_id == contact_id),
                (Message.sender_id == contact_id) & (Message.receiver_id == current_user.id)
            )
        )
        .order_by(Message.timestamp.asc())
        .all()
    )
    return messages

@router.websocket("/ws")
async def chat_websocket(
    websocket: WebSocket,
    token: str = Query(..., description="Full access JWT token"),
    db: Session = Depends(get_db)
):
    """
    Main WebSocket endpoint for chat actions.
    Handles messaging, typing indicators, delivery confirmations, and read receipts.
    """
    # Authenticate token and extract user details
    try:
        token_data = verify_token_scope(token, "full")
        user_id = token_data.user_id
        username = token_data.username
    except Exception:
        await websocket.close(code=4003)
        return
    
    # 1. Connect user and broadcast online status
    await manager.connect(user_id, websocket)
    
    # 2. Deliver pending offline messages
    try:
        offline_messages = (
            db.query(Message)
            .filter(Message.receiver_id == user_id, Message.status == "sent")
            .order_by(Message.timestamp.asc())
            .all()
        )
        
        for msg in offline_messages:
            # Deliver to the WebSocket
            await websocket.send_json({
                "type": "message",
                "id": msg.id,
                "sender_id": msg.sender_id,
                "encrypted_message": msg.encrypted_message,
                "encrypted_aes_key": msg.encrypted_aes_key,
                "timestamp": msg.timestamp.isoformat(),
                "status": "delivered"
            })
            # Update status in DB
            msg.status = "delivered"
            db.commit()
            
            # Notify the sender that the message was delivered
            await manager.send_personal_message({
                "type": "status_update",
                "message_id": msg.id,
                "status": "delivered"
            }, msg.sender_id)
            
    except Exception as e:
        print(f"Error delivering offline messages for user {user_id}: {e}")
        
    try:
        while True:
            # Receive json data from user
            data_str = await websocket.receive_text()
            data = json.loads(data_str)
            msg_type = data.get("type")
            
            if msg_type == "message":
                receiver_id = int(data.get("receiver_id"))
                encrypted_message = data.get("encrypted_message")
                encrypted_aes_key = data.get("encrypted_aes_key")
                
                if not encrypted_message or not encrypted_aes_key:
                    continue
                
                # Check if receiver exists
                receiver = db.query(User).filter(User.id == receiver_id).first()
                if not receiver:
                    await websocket.send_json({"type": "error", "message": "Recipient not found"})
                    continue
                
                # Store message in DB
                db_msg = Message(
                    sender_id=user_id,
                    receiver_id=receiver_id,
                    encrypted_message=encrypted_message,
                    encrypted_aes_key=encrypted_aes_key,
                    status="sent"
                )
                db.add(db_msg)
                db.commit()
                db.refresh(db_msg)
                
                # Check if receiver is online
                receiver_online = manager.is_user_online(receiver_id)
                if receiver_online:
                    # Deliver in real-time
                    await manager.send_personal_message({
                        "type": "message",
                        "id": db_msg.id,
                        "sender_id": user_id,
                        "encrypted_message": encrypted_message,
                        "encrypted_aes_key": encrypted_aes_key,
                        "timestamp": db_msg.timestamp.isoformat(),
                        "status": "delivered"
                    }, receiver_id)
                    
                    # Update status
                    db_msg.status = "delivered"
                    db.commit()
                    
                    # Notify sender that it is delivered
                    await websocket.send_json({
                        "type": "status_update",
                        "message_id": db_msg.id,
                        "status": "delivered"
                    })
                else:
                    # Notify sender it is sent (but not delivered)
                    await websocket.send_json({
                        "type": "status_update",
                        "message_id": db_msg.id,
                        "status": "sent"
                    })
                    
            elif msg_type == "typing":
                receiver_id = int(data.get("receiver_id"))
                is_typing = bool(data.get("is_typing"))
                
                # Forward typing status to recipient
                await manager.send_personal_message({
                    "type": "typing",
                    "sender_id": user_id,
                    "is_typing": is_typing
                }, receiver_id)
                
            elif msg_type == "read_receipt":
                sender_id = int(data.get("sender_id"))
                
                # Update status of all unread messages from this sender to 'read'
                unread_msgs = (
                    db.query(Message)
                    .filter(
                        Message.sender_id == sender_id, 
                        Message.receiver_id == user_id, 
                        Message.status != "read"
                    )
                    .all()
                )
                
                for msg in unread_msgs:
                    msg.status = "read"
                db.commit()
                
                # Notify sender that these messages were read
                await manager.send_personal_message({
                    "type": "read_receipt",
                    "reader_id": user_id
                }, sender_id)
                
    except WebSocketDisconnect:
        # Disconnect connection
        await manager.disconnect(user_id, websocket)
    except Exception as e:
        print(f"Error in chat WebSocket for user {user_id}: {e}")
        await manager.disconnect(user_id, websocket)
