
import asyncio
from collections import deque
from datetime import datetime, timezone

from fastapi import WebSocket


MAX_HISTORY_EVENTS = 100


class ConnectionManager:
    def __init__(self):
        self.active_connections: list[WebSocket] = []
        self.history: deque[dict] = deque(maxlen=MAX_HISTORY_EVENTS)
        self.heartbeat_task = None

    def _create_event(self, event: str):
        return {
            "event": event,
            "online_count": len(self.active_connections),
            "timestamp": datetime.now(timezone.utc).isoformat()
        }

    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active_connections.append(websocket)

        event = self._create_event("user_connected")
        self.history.append(event)

        await self.broadcast(event)

        if self.heartbeat_task is None or self.heartbeat_task.done():
            self.heartbeat_task = asyncio.create_task(
                self._periodic_broadcast()
            )

    async def disconnect(self, websocket: WebSocket):
        if websocket in self.active_connections:
            self.active_connections.remove(websocket)

            event = self._create_event("user_disconnected")
            self.history.append(event)

            await self.broadcast(event)

        if not self.active_connections and self.heartbeat_task:
            self.heartbeat_task.cancel()
            self.heartbeat_task = None

    async def broadcast(self, message: dict):
        stale_connections: list[WebSocket] = []
        for connection in list(self.active_connections):
            try:
                await connection.send_json(message)
            except Exception:
                stale_connections.append(connection)

        for connection in stale_connections:
            if connection in self.active_connections:
                self.active_connections.remove(connection)

        if not self.active_connections and self.heartbeat_task:
            self.heartbeat_task.cancel()
            self.heartbeat_task = None

    async def _periodic_broadcast(self):
        try:
            while self.active_connections:
                await asyncio.sleep(5)

                event = self._create_event("heartbeat")
                await self.broadcast(event)

        except asyncio.CancelledError:
            pass

    def get_online_count(self):
        return len(self.active_connections)

    def get_history(self):
        return list(self.history)


manager = ConnectionManager()
