"""
app/services/groq_service.py
Groq LLM Service — receives RAG context + question → returns concise answer
Free tier: 14,400 req/day — console.groq.com
"""

import re
import json
import logging
import urllib.request
import urllib.error

from app.core.config import settings

logger     = logging.getLogger(__name__)
GROQ_URL   = "https://api.groq.com/openai/v1/chat/completions"
SYSTEM_MSG = (
    "You are a helpful voice assistant for a company. "
    "Answer questions accurately using only the provided context. "
    "Keep answers short (2-3 sentences), clear, and natural for voice."
)

def _call_groq(messages: list) -> str:
    """Raw Groq API call."""
    payload = json.dumps({
        "model":       settings.GROQ_MODEL,
        "messages":    messages,
        "max_tokens":  120,
        "temperature": 0.1,
    }).encode("utf-8")

    req = urllib.request.Request(
        GROQ_URL,
        data    = payload,
        headers = {
            "Content-Type":  "application/json",
            "Authorization": f"Bearer {settings.GROQ_API_KEY}",
        },
        method = "POST",
    )

    with urllib.request.urlopen(req, timeout=10) as resp:
        data = json.loads(resp.read().decode("utf-8"))

    return data["choices"][0]["message"]["content"].strip()


def answer_from_context(question: str, context: str, history: str = "") -> tuple:
    """
    Given RAG context + question → ask Groq → return (answer, is_answered).
    Falls back gracefully on any error.
    """
    if not settings.GROQ_API_KEY:
        logger.info("[GROQ] No API key — skipping")
        return ("", False)

    if not context.strip():
        logger.warning("[GROQ] Empty context received")
        return ("", False)

    # Build user message
    history_part = f"\nRecent conversation:\n{history}\n" if history else ""
    user_msg = (
        f"Use the context below to answer the question.\n\n"
        f"CONTEXT:\n{context}\n"
        f"{history_part}\n"
        f"QUESTION: {question}\n\n"
        f"Rules:\n"
        f"- Answer in 2-3 sentences using ONLY the context\n"
        f"- Include specific details (prices, timings, addresses, names)\n"
        f"- If context does not contain the answer, reply: NOT_IN_DOCUMENT\n"
        f"- No bullet points, no markdown, speak naturally\n\n"
        f"ANSWER:"
    )

    messages = [
        {"role": "system", "content": SYSTEM_MSG},
        {"role": "user",   "content": user_msg},
    ]

    logger.info(f"[GROQ] Q: '{question}' | ctx={len(context)} chars")

    try:
        raw = _call_groq(messages)
        logger.info(f"[GROQ] Response: '{raw[:80]}'")

        if "NOT_IN_DOCUMENT" in raw.upper() or len(raw.strip()) < 5:
            return ("", False)

        # Clean markdown and heading prefixes
        answer = re.sub(r'\*+', '', raw)
        answer = re.sub(r'#+\s*', '', answer)
        answer = re.sub(r'^\[.*?\]\s*', '', answer).strip()
        return (answer, True)

    except urllib.error.HTTPError as e:
        body = ""
        try: body = e.read().decode()[:100]
        except: pass
        logger.warning(f"[GROQ] HTTP {e.code}: {body}")
        return ("", False)

    except Exception as exc:
        logger.warning(f"[GROQ] Error: {exc}")
        return ("", False)