"""
app/core/qa_cache.py
Persistent Q&A cache — stores manual answers + pre-answers + objection replies
Survives server restarts (saved to disk as JSON)
"""

import json
import re
import logging
from pathlib import Path
from typing import Optional, Dict, List

logger = logging.getLogger(__name__)

QA_CACHE_FILE  = Path("logs/qa_cache.json")
OBJ_CACHE_FILE = Path("logs/objection_replies.json")

# In-memory cache: { doc_id: [ {question, answer, keywords}, ... ] }
_cache: Dict[str, List[dict]] = {}

# Objection replies: { objection_type: reply_text }
_objection_replies: Dict[str, str] = {}

# ── Default objection replies (used if admin hasn't set custom ones) ──────────
DEFAULT_OBJECTION_REPLIES = {
    "price": (
        "I understand your concern about the price. "
        "We offer flexible plans and the value you get is well worth the investment. "
        "Would you like me to explain what's included?"
    ),
    "not_interested": (
        "I completely understand. May I just take a moment to share one key benefit "
        "that might be relevant for you? It will only take a few seconds."
    ),
    "already_have": (
        "That's great! Many of our customers switched from other providers because of "
        "our better support and features. Would you like to know what makes us different?"
    ),
    "callback": (
        "Of course, I respect your time. When would be a good time to call you back? "
        "I can arrange a callback at your convenience."
    ),
    "doubt": (
        "I completely understand your concern. We are a fully verified and registered company. "
        "I can share our credentials and references if you'd like."
    ),
}


# ── Load / Save ───────────────────────────────────────────────────────────────

def _load():
    """Load both caches from disk on startup."""
    global _cache, _objection_replies

    if QA_CACHE_FILE.exists():
        try:
            _cache = json.loads(QA_CACHE_FILE.read_text(encoding="utf-8"))
            total  = sum(len(v) for v in _cache.values())
            logger.info(f"[QA_CACHE] Loaded {total} cached answers from disk.")
        except Exception as e:
            logger.warning(f"[QA_CACHE] Failed to load QA cache: {e}")
            _cache = {}

    if OBJ_CACHE_FILE.exists():
        try:
            _objection_replies = json.loads(OBJ_CACHE_FILE.read_text(encoding="utf-8"))
            logger.info(f"[QA_CACHE] Loaded {len(_objection_replies)} objection replies from disk.")
        except Exception as e:
            logger.warning(f"[QA_CACHE] Failed to load objection replies: {e}")
            _objection_replies = {}


def _save_qa():
    QA_CACHE_FILE.parent.mkdir(exist_ok=True)
    QA_CACHE_FILE.write_text(
        json.dumps(_cache, indent=2, ensure_ascii=False),
        encoding="utf-8"
    )


def _save_objections():
    OBJ_CACHE_FILE.parent.mkdir(exist_ok=True)
    OBJ_CACHE_FILE.write_text(
        json.dumps(_objection_replies, indent=2, ensure_ascii=False),
        encoding="utf-8"
    )


# ── Q&A Cache ─────────────────────────────────────────────────────────────────

def _keywords(text: str) -> List[str]:
    stopwords = {
        "the","is","are","was","a","an","and","or","in","on","at",
        "to","for","of","with","i","you","me","my","what","who",
        "how","where","when","can","do","does","please","tell","about",
    }
    words = re.findall(r'\b[a-zA-Z]{3,}\b', text.lower())
    return [w for w in words if w not in stopwords]


def _match_score(question: str, entry: dict) -> float:
    q_words      = set(_keywords(question))
    cached_words = set(entry.get("keywords", []))
    if not q_words or not cached_words:
        return 0.0
    overlap = len(q_words & cached_words)
    return overlap / max(len(q_words), len(cached_words))


def save_answer(doc_id: str, question: str, answer: str):
    """Save a Q&A pair to the persistent cache."""
    if doc_id not in _cache:
        _cache[doc_id] = []

    keywords = _keywords(question)

    for entry in _cache[doc_id]:
        if _match_score(question, entry) > 0.85:
            entry["answer"]   = answer
            entry["question"] = question
            entry["keywords"] = keywords
            _save_qa()
            logger.info(f"[QA_CACHE] Updated existing answer for: '{question}'")
            return

    _cache[doc_id].append({
        "question": question,
        "answer":   answer,
        "keywords": keywords,
    })
    _save_qa()
    logger.info(f"[QA_CACHE] Saved new answer for: '{question}'")


def find_cached_answer(doc_id: str, question: str, threshold: float = 0.55) -> Optional[str]:
    """Look up a question in the cache. Returns answer if found, None otherwise."""
    entries = _cache.get(doc_id, [])
    if not entries:
        return None

    best_score  = 0.0
    best_answer = None

    for entry in entries:
        score = _match_score(question, entry)
        if score > best_score:
            best_score  = score
            best_answer = entry["answer"]

    if best_score >= threshold:
        logger.info(f"[QA_CACHE] Cache HIT (score={best_score:.2f}) for: '{question}'")
        return best_answer

    logger.info(f"[QA_CACHE] Cache MISS (best={best_score:.2f}) for: '{question}'")
    return None


def get_all_cached(doc_id: str) -> List[dict]:
    return _cache.get(doc_id, [])


def save_global_answer(question: str, answer: str):
    save_answer("__global__", question, answer)


def find_global_answer(question: str, threshold: float = 0.55) -> Optional[str]:
    return find_cached_answer("__global__", question, threshold)


# ── Objection Replies ─────────────────────────────────────────────────────────

def save_objection_reply(objection_type: str, reply: str):
    """Save admin-defined reply for an objection type."""
    _objection_replies[objection_type] = reply
    _save_objections()
    logger.info(f"[QA_CACHE] Objection reply saved for type: '{objection_type}'")


def get_objection_reply(objection_type: str) -> str:
    """Get reply for objection type. Custom reply if set, else default."""
    if objection_type in _objection_replies:
        logger.info(f"[QA_CACHE] Custom objection reply for: '{objection_type}'")
        return _objection_replies[objection_type]

    default = DEFAULT_OBJECTION_REPLIES.get(objection_type, "")
    if default:
        logger.info(f"[QA_CACHE] Default objection reply for: '{objection_type}'")
        return default

    return (
        "I understand your concern. Could I address that for you? "
        "I'd love to help find the best solution for your needs."
    )


def get_all_objection_replies() -> Dict[str, dict]:
    """Return all objection types with current replies."""
    result = {}
    for obj_type in DEFAULT_OBJECTION_REPLIES:
        result[obj_type] = {
            "type":      obj_type,
            "reply":     get_objection_reply(obj_type),
            "is_custom": obj_type in _objection_replies,
        }
    return result


# Load on import
_load()