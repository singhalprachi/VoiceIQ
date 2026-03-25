"""
app/services/twilio_service.py
Twilio telephony service — call initiation, TwiML building, status handling
"""

import logging
from typing import Optional

from twilio.rest import Client
from twilio.twiml.voice_response import VoiceResponse, Gather

from app.core.config import settings

logger = logging.getLogger(__name__)

# ── Twilio client ─────────────────────────────────────────────────────────────

def get_client() -> Client:
    if not settings.TWILIO_ACCOUNT_SID or not settings.TWILIO_AUTH_TOKEN:
        raise RuntimeError(
            "Twilio credentials missing. Check TWILIO_ACCOUNT_SID and "
            "TWILIO_AUTH_TOKEN in your .env file."
        )
    return Client(settings.TWILIO_ACCOUNT_SID, settings.TWILIO_AUTH_TOKEN)


# ── Call management ───────────────────────────────────────────────────────────

def initiate_call(to_number: str, session_id: str, doc_id: str) -> str:
    """
    Dial `to_number` and point Twilio at our TwiML greet endpoint.
    Returns the Twilio call SID.
    """
    client = get_client()
    base = settings.BASE_URL.rstrip("/")

    call = client.calls.create(
        to=to_number,
        from_=settings.TWILIO_PHONE_NUMBER,
        url=f"{base}/twiml/greet?session_id={session_id}&doc_id={doc_id}",
        status_callback=f"{base}/twiml/status?session_id={session_id}&doc_id={doc_id}",
        status_callback_method="POST",
        status_callback_event=["initiated", "ringing", "answered", "completed"],
    )

    logger.info(f"Call initiated: SID={call.sid} → {to_number}")
    return call.sid


def fetch_call_status(call_sid: str) -> str:
    """Fetch live call status from Twilio."""
    client = get_client()
    call = client.calls(call_sid).fetch()
    return call.status


# ── TwiML builders ────────────────────────────────────────────────────────────

def build_greeting_twiml(session_id: str, doc_id: str, doc_name: str) -> str:
    """
    TwiML response: greet the user then open a <Gather> for speech.
    """
    response = VoiceResponse()

    clean_name = doc_name.replace("_", " ").rsplit(".", 1)[0]
    greeting = (
        f"Hello! I can answer your questions about {clean_name}. "
        f"Please go ahead."
    )

    base = settings.BASE_URL.rstrip("/")
    action_url = f"{base}/twiml/answer?session_id={session_id}&doc_id={doc_id}"

    gather = Gather(
        input="speech",
        action=action_url,
        method="POST",
        speech_timeout=settings.STT_SPEECH_TIMEOUT,
        language=settings.STT_LANGUAGE,
    )
    gather.say(greeting, voice=settings.TTS_VOICE, language=settings.TTS_LANGUAGE)
    gather.say(
        "Go ahead.",
        voice=settings.TTS_VOICE,
        language=settings.TTS_LANGUAGE,
    )

    response.append(gather)

    # Fallback if no speech detected
    response.redirect(
        f"{base}/twiml/greet?session_id={session_id}&doc_id={doc_id}",
        method="POST",
    )

    return str(response)


def build_answer_twiml(
    session_id: str,
    doc_id: str,
    question: str,
    answer: str,
) -> str:
    """
    TwiML: read the answer back, then gather next question.
    Concise — just the answer, no repeating the question.
    """
    response = VoiceResponse()
    base = settings.BASE_URL.rstrip("/")
    action_url = f"{base}/twiml/answer?session_id={session_id}&doc_id={doc_id}"

    spoken = answer

    gather = Gather(
        input="speech",
        action=action_url,
        method="POST",
        speech_timeout=settings.STT_SPEECH_TIMEOUT,
        language=settings.STT_LANGUAGE,
    )
    gather.say(spoken, voice=settings.TTS_VOICE, language=settings.TTS_LANGUAGE)
    gather.say(
        "Any other question?",
        voice=settings.TTS_VOICE,
        language=settings.TTS_LANGUAGE,
    )

    response.append(gather)

    # Fallback
    response.redirect(
        f"{base}/twiml/greet?session_id={session_id}&doc_id={doc_id}",
        method="POST",
    )

    return str(response)


def build_no_input_twiml(session_id: str, doc_id: str) -> str:
    response = VoiceResponse()
    base = settings.BASE_URL.rstrip("/")
    response.say(
        "Sorry, I didn't catch that.",
        voice=settings.TTS_VOICE,
        language=settings.TTS_LANGUAGE,
    )
    response.redirect(
        f"{base}/twiml/greet?session_id={session_id}&doc_id={doc_id}",
        method="POST",
    )
    return str(response)


def build_error_twiml(message: str = "An error occurred.") -> str:
    response = VoiceResponse()
    response.say(message, voice=settings.TTS_VOICE, language=settings.TTS_LANGUAGE)
    response.hangup()
    return str(response)