"""
app/models/schemas.py
Pydantic request / response schemas
"""

from typing import Optional, List
from pydantic import BaseModel, Field


# ── Document ──────────────────────────────────────────────────────────────────

class DocumentUploadResponse(BaseModel):
    doc_id: str
    filename: str
    word_count: int
    preview: str
    message: str = "Document uploaded and indexed successfully."


class DocumentInfo(BaseModel):
    doc_id: str
    filename: str
    word_count: int
    preview: str


# ── Call ──────────────────────────────────────────────────────────────────────

class InitiateCallRequest(BaseModel):
    phone_number: str = Field(..., example="+14155551234")
    doc_id: str
    session_id: str


class InitiateCallResponse(BaseModel):
    call_sid: str
    session_id: str
    status: str
    message: str = "Call initiated successfully."


class CallStatusResponse(BaseModel):
    session_id: str
    call_sid: Optional[str]
    call_status: str
    phone_number: str


# ── Q&A ───────────────────────────────────────────────────────────────────────

class QAEntry(BaseModel):
    question: str
    answer: str
    timestamp: float


class QALogResponse(BaseModel):
    session_id: str
    doc_filename: str
    entries: List[QAEntry]


# ── WebSocket messages ────────────────────────────────────────────────────────

class WSMessage(BaseModel):
    event: str
    data: dict


# ── Error ─────────────────────────────────────────────────────────────────────

class ErrorResponse(BaseModel):
    detail: str
