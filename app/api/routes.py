"""
app/api/routes.py
REST API endpoints — Full Version with Admin Fixes (GET/POST Sync)
"""

import uuid
import logging
import json
from pathlib import Path
from fastapi import APIRouter, UploadFile, File, HTTPException, BackgroundTasks
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from app.core.config import settings
from app.core.session_store import CallSession, store
from app.models.schemas import (
    DocumentUploadResponse,
    DocumentInfo,
    InitiateCallRequest,
    InitiateCallResponse,
    CallStatusResponse,
    QALogResponse,
    QAEntry,
)
from app.services.document_service import register_document
from app.services.twilio_service import initiate_call
from app.services.streaming_service import emit_call_status

logger = logging.getLogger(__name__)
router = APIRouter()

ALLOWED_EXTENSIONS = {".pdf", ".txt", ".docx", ".md", ".csv"}
MAX_BYTES = settings.MAX_FILE_SIZE_MB * 1024 * 1024
ADMIN_LOG = Path("logs/admin_unanswered.json")

# ── Document upload ───────────────────────────────────────────────────────────

@router.post("/upload", response_model=DocumentUploadResponse)
async def upload_document(file: UploadFile = File(...)):
    from pathlib import Path
    ext = Path(file.filename).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(status_code=400, detail=f"Unsupported file type '{ext}'.")

    content = await file.read()
    if len(content) > MAX_BYTES:
        raise HTTPException(status_code=413, detail=f"File too large. Max {settings.MAX_FILE_SIZE_MB} MB.")

    try:
        record = await register_document(content, file.filename)
    except Exception as exc:
        logger.error(f"Document processing failed: {exc}")
        raise HTTPException(status_code=422, detail=str(exc))

    return DocumentUploadResponse(
        doc_id=record.doc_id, filename=record.filename,
        word_count=record.word_count, preview=record.preview,
    )

@router.get("/docs", response_model=list[DocumentInfo])
async def list_documents():
    return [
        DocumentInfo(doc_id=d.doc_id, filename=d.filename, word_count=d.word_count, preview=d.preview)
        for d in store.list_docs()
    ]

# ── Call initiation ───────────────────────────────────────────────────────────

@router.post("/call", response_model=InitiateCallResponse)
async def start_call(payload: InitiateCallRequest, bg: BackgroundTasks):
    doc = store.get_doc(payload.doc_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found.")

    session = store.get_session(payload.session_id)
    if not session:
        session = CallSession(
            session_id=payload.session_id,
            doc_id=payload.doc_id,
            phone_number=payload.phone_number,
        )
        store.create_session(session)

    try:
        call_sid = initiate_call(
            to_number=payload.phone_number,
            session_id=payload.session_id,
            doc_id=payload.doc_id,
        )
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Call failed: {exc}")

    session.update_status("initiated", call_sid)
    store.register_call(call_sid, payload.session_id)
    bg.add_task(emit_call_status, payload.session_id, "initiated", call_sid)

    return InitiateCallResponse(call_sid=call_sid, session_id=payload.session_id, status="initiated")

# ── Status & QA ──────────────────────────────────────────────────────────────

@router.get("/session/{session_id}/status", response_model=CallStatusResponse)
async def get_session_status(session_id: str):
    session = store.get_session(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found.")
    return CallStatusResponse(
        session_id=session.session_id, call_sid=session.call_sid,
        call_status=session.call_status, phone_number=session.phone_number,
    )

@router.get("/session/{session_id}/qa", response_model=QALogResponse)
async def get_qa_log(session_id: str):
    session = store.get_session(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found.")
    doc = store.get_doc(session.doc_id)
    return QALogResponse(
        session_id=session_id,
        doc_filename=doc.filename if doc else "unknown",
        entries=[QAEntry(question=e.question, answer=e.answer or "No answer", timestamp=e.timestamp) for e in session.qa_log],
    )

# ── Manual answer ─────────────────────────────────────────────────────────────

class AddAnswerRequest(BaseModel):
    doc_id: str
    question: str
    answer: str

@router.post("/add-answer")
async def add_manual_answer(payload: AddAnswerRequest):
    if not store.get_doc(payload.doc_id):
        raise HTTPException(status_code=404, detail="Document not found.")

    from app.core.qa_cache import save_answer
    save_answer(payload.doc_id, payload.question, payload.answer)

    from app.services.rag_service import get_index, Chunk, tokenize
    index = get_index(payload.doc_id)
    if index:
        new_chunk = Chunk(
            id      = len(index.chunks),
            text    = f"Q: {payload.question} A: {payload.answer}",
            tokens  = tokenize(payload.question + " " + payload.answer),
            heading = "Manual Answer",
        )
        index.chunks.append(new_chunk)

    return {"success": True}

# ── Add answer during live call ───────────────────────────────────────────────────

class LiveAnswerRequest(BaseModel):
    session_id: str
    question: str
    answer: str

@router.post("/add-live-answer")
async def add_live_answer(payload: LiveAnswerRequest):
    """Add answer during live call - immediately available for repeated questions"""
    session = store.get_session(payload.session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found.")
    
    # Add to cache for this specific document
    if session.doc_id:
        from app.core.qa_cache import save_answer
        save_answer(session.doc_id, payload.question, payload.answer)
        
        # Also add to RAG index for immediate availability
        from app.services.rag_service import get_index, Chunk, tokenize
        index = get_index(session.doc_id)
        if index:
            new_chunk = Chunk(
                id      = len(index.chunks),
                text    = f"Q: {payload.question} A: {payload.answer}",
                tokens  = tokenize(payload.question + " " + payload.answer),
                heading = "Live Answer",
            )
            index.chunks.append(new_chunk)
    
    return {"success": True, "message": "Answer added successfully"}

# ── Global answers ───────────────────────────────────────────────────────────

class GlobalAnswerRequest(BaseModel):
    question: str
    answer: str

@router.post("/add-global-answer")
async def add_global_answer(payload: GlobalAnswerRequest):
    from app.core.qa_cache import save_global_answer
    save_global_answer(payload.question, payload.answer)
    return {"success": True}

@router.get("/global-answers")
async def get_global_answers():
    from app.core.qa_cache import get_all_cached
    entries = get_all_cached("__global__")
    return {"entries": entries, "total": len(entries)}

# ── Admin unanswered (FIXED POST & GET) ───────────────────────────────────────

class UnansweredAdminRequest(BaseModel):
    session_id: str
    doc_id: str
    phone: str
    timestamp: str
    questions: list

@router.post("/admin/unanswered")
async def save_admin_unanswered(payload: UnansweredAdminRequest):
    ADMIN_LOG.parent.mkdir(exist_ok=True)
    existing = []
    if ADMIN_LOG.exists():
        try:
            content = ADMIN_LOG.read_text(encoding="utf-8").strip()
            if content:
                existing = json.loads(content)
        except Exception:
            existing = []
    
    existing.append({
        "session_id": payload.session_id,
        "doc_id":     payload.doc_id,
        "phone":      payload.phone,
        "timestamp":  payload.timestamp,
        "questions":  payload.questions,
    })
    ADMIN_LOG.write_text(json.dumps(existing, indent=2, ensure_ascii=False), encoding="utf-8")
    return {"success": True}

@router.get("/admin/unanswered")
async def get_admin_unanswered():
    if not ADMIN_LOG.exists():
        return {"entries": [], "total_questions": 0}
    try:
        content = ADMIN_LOG.read_text(encoding="utf-8").strip()
        if not content:
            return {"entries": [], "total_questions": 0}
        data = json.loads(content)
        total = sum(len(e.get("questions", [])) for e in data)
        return {"entries": data, "total_questions": total}
    except Exception as e:
        logger.error(f"Admin log load failed: {e}")
        return {"entries": [], "total_questions": 0}

# ── Call History ──────────────────────────────────────────────────────────────

@router.get("/history")
async def get_history():
    logs_dir = Path("logs")
    logs_dir.mkdir(exist_ok=True)
    logs  = []
    stats = {"total_calls": 0, "total_answered": 0, "total_unanswered": 0, "total_questions": 0}

    for f in sorted(logs_dir.glob("*.json"), reverse=True):
        if f.name in ("admin_unanswered.json", "qa_cache.json", "objection_replies.json"):
            continue
        try:
            data = json.loads(f.read_text(encoding="utf-8"))
            logs.append(data)
            s = data.get("summary", {})
            stats["total_calls"]      += 1
            stats["total_answered"]   += s.get("answered", 0) + s.get("answered_from_cache", 0)
            stats["total_unanswered"] += s.get("unanswered", 0)
            stats["total_questions"]  += s.get("total_questions", 0)
        except:
            pass
    return {"logs": logs, "stats": stats}

# ── Health Check ──────────────────────────────────────────────────────────────

@router.get("/health")
async def health():
    return {
        "status": "ok",
        "docs": len(store.list_docs()),
        "sessions": len(store.list_sessions())
    }