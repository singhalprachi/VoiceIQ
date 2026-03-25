"""
app/api/websocket.py
WebSocket endpoint — real-time bidirectional streaming with the browser
"""

import json
import logging
from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from app.core.connection_manager import manager
from app.core.session_store import store

logger = logging.getLogger(__name__)
router = APIRouter()


@router.websocket("/session/{session_id}")
async def websocket_session(websocket: WebSocket, session_id: str):
    """
    Browser connects here to receive real-time events:
      - call_status      → call lifecycle updates
      - stt_result       → user's speech transcript
      - agent_thinking   → agent is processing
      - answer_stream    → word-by-word answer streaming
      - error            → error messages
    """
    await manager.connect(session_id, websocket)

    # Send immediate ack - small delay already handled in connect()
    try:
        await manager.send(session_id, "connected", {
            "session_id": session_id,
            "message": "WebSocket connected. Ready for real-time updates.",
        })
    except Exception:
        pass

    try:
        # Keep connection alive; handle incoming pings / client messages
        while True:
            raw = await websocket.receive_text()
            try:
                msg = json.loads(raw)
                event = msg.get("event", "")

                if event == "ping":
                    await manager.send(session_id, "pong", {})

                elif event == "get_status":
                    session = store.get_session(session_id)
                    if session:
                        await manager.send(session_id, "call_status", {
                            "status": session.call_status,
                            "call_sid": session.call_sid,
                        })

            except json.JSONDecodeError:
                pass

    except WebSocketDisconnect:
        logger.info(f"[WS] Client disconnected: {session_id}")
    except Exception as exc:
        logger.warning(f"[WS] Unexpected error for {session_id}: {exc}")
    finally:
        await manager.disconnect(session_id)