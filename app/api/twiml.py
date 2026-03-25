"""
app/api/twiml.py
Twilio webhooks:
  /twiml/greet  → TTS greeting + open STT gather
  /twiml/answer → receive STT → Identity → Intent detect → Cache/RAG/Objection → TTS reply
  /twiml/status → call lifecycle
"""

import logging
import asyncio
import json
import re
import time
from pathlib import Path

from fastapi import Request, Response, HTTPException, Form
from fastapi.responses import PlainTextResponse
from fastapi.routing import APIRouter

from twilio.twiml.voice_response import VoiceResponse, Say, Gather
from twilio.twiml.messaging_response import MessagingResponse

from app.core.config import settings
from app.core.session_store import store, CallSession
from app.services.document_service import find_answer, register_document
from app.core.qa_cache import find_cached_answer, save_answer
from app.core.global_answers import get_global_answer
from app.core.performance import performance_tracker, track_performance
from app.services.streaming_service import (
    emit_call_status, emit_stt_result,
    emit_answer, emit_agent_thinking, emit_unanswered,
)

logger   = logging.getLogger(__name__)
router   = APIRouter()
XML_TYPE = "application/xml"
BASE     = lambda: settings.BASE_URL.rstrip("/")

GOODBYE = {
    "bye","goodbye","good bye","no thanks","no thank you","done",
    "stop","end call","that's all","thats all","that's all","nothing","exit",
    "quit","nothing else","no more","i'm done","im done","i am done",
    "thank you bye","thanks bye","ok bye","all good","i'm good","thank you",
    "thats all","that's it","that's it","this is it","this is all",
    "finish","finished","complete","no further questions","nothing else",
    "thank you for calling","thanks for the help","ok that's it","alright bye"
}

# ── Identity patterns (handled before intent detection) ───────────────────────
IDENTITY_PATTERNS = [
    "who are you", "what are you", "are you a bot", "are you human",
    "are you an ai", "who am i speaking to", "what is your name",
    "aap kaun ho", "kaun bol raha hai", "aap kya hain",
    "kaun hai aap", "aap ka naam kya hai", "are you a robot",
    "am i talking to a robot", "am i talking to a human",
]

# ── Default objection replies (used when no custom reply is set via admin) ────
DEFAULT_OBJECTION_REPLIES = {
    "price": (
        "I completely understand your concern about price. "
        "Our solution is designed to give you the best value for your investment. "
        "Would you like me to explain the key benefits that justify the cost?"
    ),
    "not_interested": (
        "I completely understand. May I just take a moment to share one key benefit that might be relevant for you? "
        "It will only take a few seconds."
    ),
    "expensive": (
        "मैं समझता हूं कि यह महंगा लग सकता है। "
        "हमारी कीमतें बहुत प्रतिस्पधय हैं और हम सर्वश्रतम मूल्य प्रदान करते हैं। "
        "क्या आप विशेष विवरण जानना चाहेंगे?"
    ),
    "default": (
        "मैं आपकी बात समझता हूं। "
        "क्या आप मुझे कुछ और जानना चाहेंगे?"
    ),
    "already_have": (
        "That's great to hear! Many of our best customers came to us after using "
        "other solutions. Would you be open to a quick comparison to see if we offer "
        "anything additional that your current solution may not cover?"
    ),
    "callback": (
        "Absolutely, no problem at all. When would be the best time to reach you? "
        "I can schedule a callback at your convenience."
    ),
    "doubt": (
        "That's a very fair concern and I appreciate you being upfront. "
        "We are a fully registered and certified company. "
        "I would be happy to share our credentials and references. "
        "What would help you feel more confident about us?"
    ),
}

FALLBACK_REPLY = (
    "Thank you for sharing that. "
    "I understand your concern and I would love to address it. "
    "Could you tell me a bit more so I can help you better?"
)


def _is_goodbye(text: str) -> bool:
    t = text.lower().strip()
    return any(p in t for p in GOODBYE)


def _xml(twiml) -> Response:
    return Response(content=str(twiml), media_type=XML_TYPE)


def _gather(session_id: str, doc_id: str, speech_timeout: str = None) -> Gather:
    return Gather(
        input                  = "speech",
        action                 = f"{BASE()}/twiml/answer?session_id={session_id}&doc_id={doc_id}",
        method                 = "POST",
        speech_timeout         = speech_timeout or settings.STT_SPEECH_TIMEOUT,
        language               = settings.STT_LANGUAGE,
        action_on_empty_result = False,  # Don't submit on empty result - wait for user to speak
        hints                  = ["Please ask your question about the document."],  # Guide user
    )


def _save_log(session_id: str, doc_id: str):
    session = store.get_session(session_id)
    if not session:
        return
    doc      = store.get_doc(doc_id)
    doc_name = doc.filename if doc else "unknown"
    try:
        save_call_log(
            session_id   = session_id,
            phone_number = session.phone_number,
            doc_filename = doc_name,
            qa_log       = session.qa_log,
            unanswered   = session.unanswered,
        )
        logger.info(f"[LOG] Saved for {session_id[:8]}")
    except Exception as e:
        logger.error(f"[LOG] Failed: {e}")


def _get_objection_reply(objection_type: str) -> str:
    """
    Get objection reply — custom (from admin) first, then default, then fallback.
    Guarantees a non-empty string is always returned.
    """
    from app.core.qa_cache import get_objection_reply
    reply = get_objection_reply(objection_type)
    if reply and reply.strip():
        return reply.strip()
    return DEFAULT_OBJECTION_REPLIES.get(objection_type, FALLBACK_REPLY)


def _check_identity(text: str) -> str | None:
    """
    Check if user is asking who the agent is.
    Returns a reply string if matched, None otherwise.
    Checks saved global answer first, then uses a safe default.
    """
    normalized = text.lower().strip()
    # Remove punctuation for matching
    import re
    normalized = re.sub(r"[^\w\s]", " ", normalized)
    normalized = re.sub(r"\s+", " ", normalized).strip()

    for pattern in IDENTITY_PATTERNS:
        if pattern in normalized:
            from app.core.qa_cache import find_global_answer
            saved = find_global_answer("who are you")
            if saved and saved.strip():
                return saved.strip()
            # Safe default if no global answer saved
            return (
                "I am an AI voice assistant. I can answer your questions "
                "based on the information provided to me. How can I help you?"
            )
    return None


def _build_reply_response(
    r: VoiceResponse,
    session_id: str,
    doc_id: str,
    answer_text: str,
) -> Response:
    """Helper — attach TTS + follow-up gather to response and return XML."""
    # Log TTS generation start
    tts_start = time.time()
    
    # Ensure answer is not truncated and is complete
    if not answer_text or not answer_text.strip():
        answer_text = "I'm sorry, I couldn't find that information."
    
    # Better truncation - complete sentences only
    if len(answer_text) > 1500:  # Increased back to 1500 for complete answers
        # Try to end at a complete sentence
        sentences = answer_text.split('. ')
        truncated = ""
        for sentence in sentences:
            if len(truncated + sentence + '. ') <= 1500:
                truncated += sentence + '. '
            else:
                break
        if truncated:
            answer_text = truncated.strip()
        else:
            answer_text = answer_text[:1497] + "..."
        logger.warning(f"[TTS] Answer truncated to complete sentences: {len(answer_text)} chars")
    
    # Clean up answer for better TTS
    answer_text = answer_text.replace('\n', ' ').replace('  ', ' ').strip()
    
    # Log TTS completion
    tts_latency = (time.time() - tts_start) * 1000
    logger.info(f"[PERF] TTS generation: {tts_latency:.2f}ms, answer_length: {len(answer_text)}")
    
    # Main answer with normal response time
    g = _gather(session_id, doc_id, speech_timeout="2")  # Normal 2 seconds for quick response
    g.say(answer_text, voice=settings.TTS_VOICE, language=settings.TTS_LANGUAGE)
    r.append(g)

    # Follow-up question with quick timeout
    g2 = _gather(session_id, doc_id, speech_timeout="2")  # Quick 2 seconds for next question
    g2.say("Any other question?", voice=settings.TTS_VOICE)
    r.append(g2)

    r.redirect(f"{BASE()}/twiml/greet?session_id={session_id}&doc_id={doc_id}", method="POST")
    return _xml(r)


# ── /twiml/greet ──────────────────────────────────────────────────────────────

@router.api_route("/greet", methods=["GET", "POST"])
async def greet(request: Request):
    params     = dict(request.query_params)
    session_id = params.get("session_id", "")
    doc_id     = params.get("doc_id", "")

    doc = store.get_doc(doc_id)
    if not doc:
        r = VoiceResponse()
        r.say("Sorry, document not found. Goodbye.", voice=settings.TTS_VOICE)
        r.hangup()
        return _xml(r)

    session = store.get_session(session_id)
    if session:
        session.update_status("in-progress")
        asyncio.create_task(emit_call_status(session_id, "in-progress", session.call_sid))

    from app.core.qa_cache import find_global_answer
    greeting_answer = find_global_answer("who are you")

    doc_name = doc.filename.rsplit(".", 1)[0].replace("_", " ")
    r = VoiceResponse()
    g = _gather(session_id, doc_id)

    if greeting_answer:
        g.say(
            f"{greeting_answer} I can answer your questions about {doc_name}. Please go ahead.",
            voice    = settings.TTS_VOICE,
            language = settings.TTS_LANGUAGE,
        )
    else:
        g.say(
            f"Hello! I can answer your questions about {doc_name}. Please go ahead.",
            voice    = settings.TTS_VOICE,
            language = settings.TTS_LANGUAGE,
        )

    r.append(g)
    r.redirect(f"{BASE()}/twiml/greet?session_id={session_id}&doc_id={doc_id}", method="POST")
    return _xml(r)


# ── /twiml/answer ─────────────────────────────────────────────────────────────

@router.post("/answer")
async def answer(
    request:      Request,
    SpeechResult: str = Form(default=""),
    Confidence:   str = Form(default=""),
):
    """Receive STT → Identity → Intent detect → Cache/RAG/Objection → TTS reply"""
    
    # Initialize performance tracker for this request
    performance_tracker.__init__()
    
    params     = dict(request.query_params)
    session_id = params.get("session_id", "")
    doc_id     = params.get("doc_id", "")

    r = VoiceResponse()

    # ── No speech detected ────────────────────────────────────────────────────
    if not SpeechResult.strip():
        g = _gather(session_id, doc_id, speech_timeout="2")  # Normal 2 seconds timeout
        g.say("I didn't catch that. Please ask your question.", voice=settings.TTS_VOICE)
        r.append(g)
        return _xml(r)

    question = SpeechResult.strip()
    logger.info(f"[STT] '{question}'")

    # ── Goodbye detection ─────────────────────────────────────────────────────
    if _is_goodbye(question):
        _save_log(session_id, doc_id)
        session = store.get_session(session_id)
        if session:
            session.update_status("completed")
            asyncio.create_task(emit_call_status(session_id, "completed", session.call_sid))
        
        # Quick goodbye without waiting for long TTS
        r.say("Thank you for calling. Goodbye!", voice=settings.TTS_VOICE)
        r.hangup()
        return _xml(r)

    # ── Stream STT to browser ─────────────────────────────────────────────────
    asyncio.create_task(emit_stt_result(session_id, question))
    asyncio.create_task(emit_agent_thinking(session_id))

    session = store.get_session(session_id)
    context = session.get_context(last_n=2) if session else ""

    # ══════════════════════════════════════════════════════════════════════════
    # BOX 0 — IDENTITY CHECK  (NEW)
    # Triggered before everything else — handles "who are you", "are you a bot"
    # Uses saved global answer if set, otherwise safe built-in default
    # Never falls through to RAG — always answered immediately
    # ══════════════════════════════════════════════════════════════════════════
    identity_reply = _check_identity(question)
    if identity_reply:
        logger.info(f"[BOX-0 IDENTITY] reply='{identity_reply[:60]}...'")
        if session:
            session.add_qa(question, identity_reply)
        asyncio.create_task(emit_answer(session_id, question, identity_reply, 1.0))
        return _build_reply_response(r, session_id, doc_id, identity_reply)

    # ── Intent Detection ──────────────────────────────────────────────────────
    from app.services.intent_service import detect_intent
    intent, objection_type, intent_conf = detect_intent(question)
    logger.info(f"[INTENT] intent={intent}, type={objection_type}, conf={intent_conf:.2f}")

    answer = None
    is_answered = False
    confidence  = 0.0

    # ══════════════════════════════════════════════════════════════════════════
    # BOX 1 — OBJECTION HANDLING
    # Triggered when intent == "objection"
    # Source: custom admin replies → built-in defaults → generic fallback
    # Never returns None — call is always continued, never dropped
    # ══════════════════════════════════════════════════════════════════════════
    if intent == "objection":
        answer = _get_objection_reply(objection_type)  # always non-empty
        is_answered = True
        confidence  = 1.0
        logger.info(f"[BOX-1 OBJECTION] type={objection_type} | reply='{answer[:60]}...'")

        if session:
            session.add_qa(f"[OBJECTION:{objection_type}] {question}", answer)

        asyncio.create_task(emit_answer(session_id, question, answer, confidence))

    # ══════════════════════════════════════════════════════════════════════════
    # BOX 2 — DOCUMENT / QUESTION HANDLING
    # Triggered when intent == "question"
    # Source: global cache → doc cache → full RAG pipeline
    # ══════════════════════════════════════════════════════════════════════════
    else:
        from app.core.qa_cache import find_global_answer, find_cached_answer

        # Step 1: Global cache (identity, greetings)
        global_hit = find_global_answer(question)
        if global_hit:
            answer = global_hit
            is_answered = True
            confidence  = 1.0
            logger.info(f"[BOX-2 QUESTION] Global cache HIT")
        
        # Step 2: Doc-specific cache (admin manual answers)
        if not answer:
            cached = find_cached_answer(doc_id, question)
            if cached:
                answer = cached
                is_answered = True
                confidence  = 1.0
                logger.info(f"[BOX-2 QUESTION] Doc cache HIT")
        
        # Step 3: Mini LLM answer generation
        if not answer:
            performance_tracker.log_stage("rag_pipeline_start", {
                'question': question,
                'doc_id': doc_id,
                'context_length': len(context)
            })
            
            result = find_answer(doc_id, question, context)
            
            # Handle different return formats from find_answer
            if isinstance(result, tuple) and len(result) >= 3:
                answer, confidence, is_answered = result[0], result[1], result[2]
            elif isinstance(result, tuple) and len(result) == 2:
                answer, confidence = result[0], result[1]
                is_answered = confidence > 0.1
            else:
                answer = str(result) if result else "I couldn't generate an answer."
                confidence = 0.0
                is_answered = False
            
            performance_tracker.log_stage("rag_pipeline_complete", {
                'confidence': confidence,
                'is_answered': is_answered,
                'answer_length': len(answer) if answer else 0
            })
            
            logger.info(f"[BOX-2 QUESTION] RAG result | conf={confidence:.2f} | answered={is_answered}")
        
        # IMPORTANT: Always log ALL questions to admin for monitoring
        # This way admin can see what users are asking and improve answers
        document_answered = is_answered and confidence < 1.0  # Only document answers, not global
        
        if session:
            if document_answered:
                session.add_qa(question, answer)
            else:
                # ALWAYS log to admin unanswered for monitoring, even if global answer exists
                session.add_unanswered(question)
                logger.info(f"[ADMIN LOG] Question logged for monitoring: {question}")
        
        if is_answered:
            asyncio.create_task(emit_answer(session_id, question, answer, confidence))
        else:
            asyncio.create_task(emit_unanswered(session_id, question))

    # ── Safety guard — should never be None at this point ────────────────────
    if not answer or not answer.strip():
        logger.warning(f"[TWIML] answer was empty/None — using fallback. intent={intent}")
        # Better fallback messages in Hindi/English mix
        fallback_messages = [
            "I'm sorry, I couldn't find that information in the document.",
            "मैं वह जानकारा हूं कि मुझे इस बारे में यह जानकार नहीं मिला।",
            "I don't have information about that topic.",
            "मुझे पास इस विषय की जानकार नहीं है। कृपया अन्य प्रश्न पूछें।"
        ]
        import random
        answer = random.choice(fallback_messages)

    # ── TTS Reply ─────────────────────────────────────────────────────────────
    return _build_reply_response(r, session_id, doc_id, answer)


# ── /twiml/status ─────────────────────────────────────────────────────────────

@router.post("/status")
async def status(
    request:    Request,
    session_id: str = Form(default=""),
    doc_id: str = Form(default=""),
):
    """Call lifecycle webhook — emit real-time status to browser."""
    
    # Get parameters from multiple sources with better logging
    params = dict(request.query_params)
    form_data = await request.form()
    
    # Try multiple sources for parameters
    if not session_id:
        session_id = params.get("session_id", "")
    if not session_id:
        session_id = form_data.get("session_id", "")
    if not session_id:
        session_id = request.headers.get("X-Session-ID", "")
    
    if not doc_id:
        doc_id = params.get("doc_id", "")
    if not doc_id:
        doc_id = form_data.get("doc_id", "")
    if not doc_id:
        doc_id = request.headers.get("X-Doc-ID", "")
    
    # Log all parameter sources for debugging
    logger.info(f"[STATUS] Parameters - Query: {dict(request.query_params)}, Form: {dict(form_data)}, Headers: {dict(request.headers)}")
    logger.info(f"[STATUS] Final - session_id: '{session_id}', doc_id: '{doc_id}'")
    
    # Validate required parameters
    if not session_id or not doc_id:
        logger.warning(f"[STATUS] Missing required parameters - session_id: '{session_id}', doc_id: '{doc_id}'")
        # Return a default status instead of error for better UX
        return PlainTextResponse(
            "Voice Bot Status: Active\n"
            "Performance monitoring: Running\n"
            "Note: Missing session parameters"
        )
    
    session = store.get_session(session_id)
    if not session:
        logger.warning(f"[STATUS] Session not found: {session_id}")
        raise HTTPException(status_code=404, detail="Session not found")

    # Log performance summary
    try:
        perf_summary = performance_tracker.get_summary()
        logger.info(f"[PERF] Session summary: {perf_summary}")
        
        return PlainTextResponse(
            f"Call status: {session.call_status}\n"
            f"Performance: {perf_summary.get('stage_count', 0)} stages, "
            f"Total time: {perf_summary.get('total_session_time_ms', 0):.2f}ms"
        )
    except Exception as e:
        logger.error(f"[PERF] Error getting performance summary: {e}")
        # Return a basic status even if performance tracking fails
        return PlainTextResponse(
            f"Call status: {session.call_status if 'session' in locals() else 'unknown'}\n"
            f"Performance monitoring error: {str(e)}\n"
            f"Session ID: {session_id if 'session_id' in locals() else 'unknown'}"
        )