"""
app/core/session_store.py
In-memory session store — tracks document + call state per session
Now includes unanswered questions tracking
"""

import time
from typing import Dict, Optional, List
from dataclasses import dataclass, field


@dataclass
class QAEntry:
    question: str
    answer: str
    answered: bool = True          # False = unanswered
    timestamp: float = field(default_factory=time.time)


@dataclass
class UnansweredEntry:
    question: str
    timestamp: float = field(default_factory=time.time)


@dataclass
class CallSession:
    session_id: str
    doc_id: str
    phone_number: str
    call_sid: Optional[str] = None
    call_status: str = "idle"
    qa_log: List[QAEntry] = field(default_factory=list)
    unanswered: List[UnansweredEntry] = field(default_factory=list)
    created_at: float = field(default_factory=time.time)
    updated_at: float = field(default_factory=time.time)

    def add_qa(self, question: str, answer: str):
        """Add a successfully answered question."""
        self.qa_log.append(QAEntry(question=question, answer=answer, answered=True))
        self.updated_at = time.time()

    def get_context(self, last_n: int = 3) -> str:
        """Return last N answered Q&A pairs as context string."""
        recent = [e for e in self.qa_log if e.answered][-last_n:]
        if not recent:
            return ""
        context = "Previous conversation:\n"
        for e in recent:
            context += f"Q: {e.question}\nA: {e.answer}\n"
        return context

    def add_unanswered(self, question: str):
        """Add a question that could not be answered from the document."""
        self.unanswered.append(UnansweredEntry(question=question))
        # Also add to qa_log with answered=False for complete history
        self.qa_log.append(QAEntry(
            question=question,
            answer="[Not found in document]",
            answered=False
        ))
        self.updated_at = time.time()

    def update_status(self, status: str, call_sid: Optional[str] = None):
        self.call_status = status
        if call_sid:
            self.call_sid = call_sid
        self.updated_at = time.time()

    @property
    def answered_count(self) -> int:
        return sum(1 for q in self.qa_log if q.answered)

    @property
    def unanswered_count(self) -> int:
        return len(self.unanswered)


@dataclass
class DocumentRecord:
    doc_id: str
    filename: str
    text: str
    word_count: int
    preview: str
    uploaded_at: float = field(default_factory=time.time)


class SessionStore:
    def __init__(self):
        self._docs: Dict[str, DocumentRecord] = {}
        self._sessions: Dict[str, CallSession] = {}
        self._call_to_session: Dict[str, str] = {}

    def save_doc(self, record: DocumentRecord):
        self._docs[record.doc_id] = record

    def get_doc(self, doc_id: str) -> Optional[DocumentRecord]:
        return self._docs.get(doc_id)

    def list_docs(self) -> List[DocumentRecord]:
        return list(self._docs.values())

    def create_session(self, session: CallSession):
        self._sessions[session.session_id] = session

    def get_session(self, session_id: str) -> Optional[CallSession]:
        return self._sessions.get(session_id)

    def get_session_by_call(self, call_sid: str) -> Optional[CallSession]:
        sid = self._call_to_session.get(call_sid)
        if sid:
            return self._sessions.get(sid)
        for s in self._sessions.values():
            if s.call_sid == call_sid:
                self._call_to_session[call_sid] = s.session_id
                return s
        return None

    def register_call(self, call_sid: str, session_id: str):
        self._call_to_session[call_sid] = session_id

    def list_sessions(self) -> List[CallSession]:
        return list(self._sessions.values())


store = SessionStore()