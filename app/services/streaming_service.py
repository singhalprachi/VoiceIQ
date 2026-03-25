"""
app/services/streaming_service.py
Real-time streaming — pushes events to browser via WebSocket
Fixed: no duplicate answer streaming
"""

import asyncio
import logging
import random
from datetime import datetime
from typing import Optional

from app.core.connection_manager import manager

logger = logging.getLogger(__name__)


async def emit_call_status(session_id: str, status: str, call_sid: Optional[str] = None):
    await manager.send(session_id, "call_status", {
        "status":   status,
        "call_sid": call_sid,
    })


async def emit_stt_result(session_id: str, transcript: str):
    await manager.send(session_id, "stt_result", {
        "transcript": transcript,
    })


async def emit_answer(session_id: str, question: str, answer: str, confidence: float):
    """Stream answer — send final message only (no word-by-word to avoid duplicates)."""
    if not answer.strip():
        return

    # Send final answer directly — no intermediate streaming
    await manager.send(session_id, "answer_stream", {
        "partial":    answer,
        "done":       True,
        "question":   question,
        "confidence": confidence,
    })


async def emit_agent_thinking(session_id: str):
    await manager.send(session_id, "agent_thinking", {"thinking": True})


async def emit_unanswered(session_id: str, question: str):
    """Emit unanswered question event with better Hindi/English messages."""
    # Better messages for unanswered questions
    unanswered_messages = [
        f"I couldn't find information about: {question}",
        f"मैं वह जानकारा हूं कि मुझे इस बारे में '{question}' के बारे में जानकार नहीं मिला।",
        f"Sorry, I don't have details about: {question}",
        f"कृपया करने के लिए मुझे पास इस बारे में '{question}' की जानकार नहीं है।"
    ]
    
    message = random.choice(unanswered_messages)
    
    await manager.send(session_id, "unanswered", {
        "session_id": session_id,
        "question": question,
        "message": message,
        "timestamp": datetime.utcnow().isoformat()
    })


async def emit_error(session_id: str, message: str):
    await manager.send(session_id, "error", {"message": message})


async def emit_doc_loaded(session_id: str, doc_id: str, filename: str, word_count: int):
    await manager.send(session_id, "doc_loaded", {
        "doc_id":     doc_id,
        "filename":   filename,
        "word_count": word_count,
    })