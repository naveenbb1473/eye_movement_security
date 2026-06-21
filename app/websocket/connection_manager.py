import json
from typing import Dict, List
from fastapi import WebSocket

class ConnectionManager:
    def __init__(self):
        # Map user_id to a list of active WebSockets (allows multi-tab logging)
        self.active_connections: Dict[int, List[WebSocket]] = {}

    async def connect(self, user_id: int, websocket: WebSocket):
        await websocket.accept()
        if user_id not in self.active_connections:
            self.active_connections[user_id] = []
        self.active_connections[user_id].append(websocket)
        
        # Broadcast that this user is now online
        await self.broadcast_status(user_id, "online")

    async def disconnect(self, user_id: int, websocket: WebSocket):
        if user_id in self.active_connections:
            if websocket in self.active_connections[user_id]:
                self.active_connections[user_id].remove(websocket)
            if not self.active_connections[user_id]:
                del self.active_connections[user_id]
                # Broadcast that user is offline
                await self.broadcast_status(user_id, "offline")

    async def send_personal_message(self, message: dict, user_id: int):
        """Send a JSON payload to a specific user ID's open WebSockets."""
        if user_id in self.active_connections:
            disconnected_websockets = []
            for websocket in self.active_connections[user_id]:
                try:
                    await websocket.send_json(message)
                except Exception:
                    disconnected_websockets.append(websocket)
            
            # Clean up stale connections
            for ws in disconnected_websockets:
                self.active_connections[user_id].remove(ws)
            if not self.active_connections[user_id]:
                del self.active_connections[user_id]
                await self.broadcast_status(user_id, "offline")

    async def broadcast_status(self, user_id: int, status: str):
        """Notify all connected users that this user's online status has changed."""
        status_message = {
            "type": "status_update",
            "user_id": user_id,
            "status": status
        }
        for uid, connections in list(self.active_connections.items()):
            # Don't send status update to oneself
            if uid == user_id:
                continue
            disconnected_websockets = []
            for ws in connections:
                try:
                    await ws.send_json(status_message)
                except Exception:
                    disconnected_websockets.append(ws)
            # Cleanup
            for ws in disconnected_websockets:
                connections.remove(ws)
            if not connections:
                del self.active_connections[uid]

    def is_user_online(self, user_id: int) -> bool:
        """Check if user has any active WebSocket connections."""
        return user_id in self.active_connections

manager = ConnectionManager()
