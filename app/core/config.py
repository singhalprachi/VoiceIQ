"""
app/core/config.py
Centralised settings loaded from .env via pydantic-settings
"""

from pydantic_settings import BaseSettings
from functools import lru_cache


class Settings(BaseSettings):
    # ── Server ────────────────────────────────────────────────────────────────
    PORT: int = 8000
    BASE_URL: str = "https://gilda-preanaphoral-vertie.ngrok-free.dev"   # ngrok / production URL

    # ── Twilio ────────────────────────────────────────────────────────────────
    TWILIO_ACCOUNT_SID: str = ""
    TWILIO_AUTH_TOKEN: str = ""
    TWILIO_PHONE_NUMBER: str = ""                        # e.g. +14155551234

    # ── Polly voice (used in TwiML <Say>) ─────────────────────────────────────
    TTS_VOICE: str = "Polly.Joanna"
    TTS_LANGUAGE: str = "en-US"

    # ── STT settings ──────────────────────────────────────────────────────────
    STT_LANGUAGE: str = "en-US"
    STT_SPEECH_TIMEOUT: str = "auto"

    # ── Document processing ───────────────────────────────────────────────────
    # ── Groq AI (Free — console.groq.com) ───────────────────────────────────────
    GROQ_API_KEY: str = ""
    GROQ_MODEL: str = "llama3-8b-8192"   # Fast + free

    # ── AI Provider — which one to use first ──────────────────────────────────
    # Options: "groq", "keyword"
    AI_PROVIDER: str = "groq"

    MAX_FILE_SIZE_MB: int = 10
    UPLOAD_DIR: str = "uploads"

    # ── Hugging Face Model Cache ───────────────────────────────────────────────
    HF_HOME: str = "D:\\huggingface_cache"
    TRANSFORMERS_CACHE: str = "D:\\huggingface_cache\\transformers"
    SENTENCE_TRANSFORMERS_HOME: str = "D:\\huggingface_cache\\sentence-transformers"
    
    # ── Embedding Model Configuration ───────────────────────────────────────────
    EMBEDDING_MODEL: str = "all-MiniLM-L6-v2"  # Lighter model (23MB vs 1.1GB)

    class Config:
        env_file = ".env"
        extra = "ignore"


@lru_cache()
def get_settings() -> Settings:
    return Settings()


settings = get_settings()