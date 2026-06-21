from fastapi import APIRouter, Depends, HTTPException, WebSocket, WebSocketDisconnect, Query
from sqlalchemy.orm import Session
from app.database import get_db
from app.schemas.eye_template import EyeTemplateCreate
from app.services.eye_service import enroll_eye_sequence
from app.services.auth_service import get_temp_user, decode_token, verify_token_scope
from app.eye_tracking.tracker import GazeTracker
import json
import base64

router = APIRouter(prefix="/api/eye-enroll", tags=["Eye Biometrics"])

@router.post("/enroll")
def enroll_biometric(
    template_in: EyeTemplateCreate, 
    token: str = Query(..., description="Temporary token with eye_auth_pending scope"),
    db: Session = Depends(get_db)
):
    """
    Enroll a new eye biometric template sequence.
    Requires a valid temporary token obtained after registration or password login.
    """
    user = get_temp_user(token, db)
    enroll_eye_sequence(db, user.id, template_in.eye_sequence)
    return {"detail": "Eye biometric template enrolled successfully"}

@router.websocket("/gaze-stream")
async def gaze_stream_websocket(
    websocket: WebSocket,
    token: str = Query(..., description="Access token or temporary token")
):
    """
    WebSocket endpoint for real-time camera streaming.
    Receives base64-encoded video frames from the client, processes them using GazeTracker,
    and returns detected gaze state along with annotated tracking visual frames.
    """
    # Authenticate token before accepting WebSocket connection
    try:
        payload = decode_token(token)
        username = payload.get("username")
        scope = payload.get("scope")
        if not username or scope not in ["eye_auth_pending", "full"]:
            raise Exception("Invalid token scope")
    except Exception as e:
        await websocket.close(code=4003)  # Forbidden/Unauthorized
        return

    # Accept the connection
    await websocket.accept()
    
    # Initialize a new gaze tracker instance for this stream session
    tracker = GazeTracker()
    
    try:
        while True:
            # Receive frame data from client
            # Format expected: JSON message containing {"frame": "base64_encoded_jpeg_string"}
            data = await websocket.receive_text()
            payload = json.loads(data)
            base64_frame = payload.get("frame")
            
            if not base64_frame:
                continue
                
            # Clean base64 string if it contains prefix data (e.g. data:image/jpeg;base64,)
            if "," in base64_frame:
                base64_frame = base64_frame.split(",")[1]
                
            try:
                frame_bytes = base64.b64decode(base64_frame)
            except Exception:
                await websocket.send_json({"error": "Invalid base64 encoding"})
                continue
                
            # Process the frame using tracker
            gaze_state, annotated_frame_b64 = tracker.process_frame(frame_bytes)
            
            # Send result back to client
            # Send the gaze direction and the annotated frame to show on client screen
            response = {
                "gaze": gaze_state,
                "frame": f"data:image/jpeg;base64,{annotated_frame_b64}"
            }
            await websocket.send_json(response)
            
    except WebSocketDisconnect:
        # Client closed the connection
        pass
    except Exception as e:
        # Other unexpected errors
        print(f"Error in gaze stream WebSocket: {e}")
        try:
            await websocket.close()
        except Exception:
            pass
