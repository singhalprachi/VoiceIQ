"""
app/core/connection_manager.py
WebSocket connection manager — handles real-time streaming to browser clients
"""

import json
import asyncio
from typing import Dict, Optional
from fastapi import WebSocket
import logging

logger = logging.getLogger(__name__)


class ConnectionManager:
    """
    Manages active WebSocket connections.
    Each session_id maps to one browser WebSocket.
    """

    def __init__(self):
        self._connections: Dict[str, WebSocket] = {}
        self._lock = asyncio.Lock()

    # ── Lifecycle ─────────────────────────────────────────────────────────────

    async def connect(self, session_id: str, websocket: WebSocket):
        await websocket.accept()
        async with self._lock:
            self._connections[session_id] = websocket
        logger.info(f"[WS] Connected: {session_id}")

    async def disconnect(self, session_id: str):
        async with self._lock:
            self._connections.pop(session_id, None)
        logger.info(f"[WS] Disconnected: {session_id}")

    # ── Send helpers ──────────────────────────────────────────────────────────

    async def send(self, session_id: str, event: str, data: dict):
        """Send a typed event to a specific session."""
        ws = self._connections.get(session_id)
        if not ws:
            return
        try:
            payload = json.dumps({"event": event, "data": data})
            await ws.send_text(payload)
        except Exception as exc:
            logger.warning(f"[WS] Send failed for {session_id}: {exc}")
            await self.disconnect(session_id)

    async def broadcast(self, event: str, data: dict):
        """Broadcast to all connected sessions."""
        dead = []
        for sid, ws in list(self._connections.items()):
            try:
                await ws.send_text(json.dumps({"event": event, "data": data}))
            except Exception:
                dead.append(sid)
        for sid in dead:
            await self.disconnect(sid)

    def is_connected(self, session_id: str) -> bool:
        return session_id in self._connections

    @property
    def active_count(self) -> int:
        return len(self._connections)


# ── Singleton ─────────────────────────────────────────────────────────────────

manager = ConnectionManager()
