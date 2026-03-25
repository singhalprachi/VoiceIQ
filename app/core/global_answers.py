"""
app/core/global_answers.py
Global answers for common questions (identity, greetings, etc.)
"""

import logging
from typing import Optional

logger = logging.getLogger(__name__)

# Common global answers
GLOBAL_ANSWERS = {
    # Identity questions
    "who are you": "I am an AI voice assistant. I can answer your questions based on the information provided in the document.",
    "what is your name": "I am an AI voice assistant designed to help you with information from the document.",
    "what are you": "I am an AI voice assistant. I can answer your questions based on the information provided in the document.",
    
    # Greeting responses
    "hello": "Hello! I am your AI voice assistant. How can I help you today?",
    "hi": "Hi there! I'm your AI voice assistant. What would you like to know?",
    "good morning": "Good morning! I'm here to help you with any questions you may have.",
    "good evening": "Good evening! How can I assist you today?",
    
    # Common conversational responses
    "how are you": "I'm doing well, thank you for asking! I'm ready to help you with any questions.",
    "thank you": "You're welcome! Is there anything else I can help you with?",
    "thanks": "You're welcome! Let me know if you need any other assistance.",
    
    # Fallback responses
    "i don't know": "I'm not sure about that. Let me help you with something else from the document.",
    "unknown": "I'm not familiar with that topic. Could you ask something related to the document?",
}

def get_global_answer(question: str) -> Optional[str]:
    """
    Check if question matches any global answer patterns.
    Returns the corresponding answer if found, None otherwise.
    """
    if not question:
        return None
    
    question_lower = question.lower().strip()
    
    # Check for exact matches first
    if question_lower in GLOBAL_ANSWERS:
        answer = GLOBAL_ANSWERS[question_lower]
        logger.info(f"[GLOBAL] Exact match: '{question}' -> '{answer[:50]}...'")
        return answer
    
    # Check for partial matches
    for key, answer in GLOBAL_ANSWERS.items():
        if key in question_lower:
            logger.info(f"[GLOBAL] Partial match: '{question}' contains '{key}'")
            return answer
    
    logger.debug(f"[GLOBAL] No match found for: '{question}'")
    return None

def add_global_answer(question: str, answer: str):
    """
    Add a new global answer to the system.
    """
    GLOBAL_ANSWERS[question.lower().strip()] = answer
    logger.info(f"[GLOBAL] Added global answer: '{question}' -> '{answer[:50]}...'")

def list_global_answers() -> dict:
    """Return all global answers for debugging."""
    return GLOBAL_ANSWERS.copy()
