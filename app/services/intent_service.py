"""
app/services/intent_service.py
Intent classifier — detects QUESTION vs OBJECTION
Supports English + Hindi/Hinglish patterns
No external API needed
FIX: Pre-normalize all patterns to fix apostrophe mismatch bug
FIX: Added missing short-form patterns (not interested, price are high etc.)
"""

import re
import logging
from typing import Tuple

logger = logging.getLogger(__name__)


# ══════════════════════════════════════════════════════════════════════════════
# OBJECTION PATTERNS
# ══════════════════════════════════════════════════════════════════════════════

OBJECTION_PATTERNS = {

    # ── Price Objection ───────────────────────────────────────────────────────
    "price": [
        # English
        "it's too expensive", "its too expensive", "that is too expensive",
        "way too expensive", "this is very expensive", "this is quite expensive",
        "too costly for me", "that's too costly", "that is too costly",
        "it is very costly", "it costs too much", "that costs too much",
        "price is too high", "price are too high", "price are very high",
        "price is very high", "prices are high", "prices are very high",
        "the price is high", "your price is very high",
        "pricing is too high", "this is out of my budget", "out of my budget",
        "doesn't fit my budget", "does not fit my budget",
        "not within my budget", "we don't have that kind of budget",
        "we do not have budget for this", "cannot afford this",
        "can't afford it", "i can't afford that", "we cannot afford",
        "not affordable", "too much money", "that's a lot of money",
        "that is a lot of money", "charging too much",
        "you are charging too much", "that's way more than we expected",
        "higher than expected", "more than i expected",
        "more than we expected", "can you reduce the price",
        "can i get a discount", "is there any discount",
        "any discount available", "do you offer any discount",
        "can you lower the price", "can the price be reduced",
        "what about a lower price", "cheaper option",
        "do you have something cheaper",
        "looking for something more affordable", "need something cheaper",
        "very high price", "too high",
        # Hindi / Hinglish
        "bahut mehenga hai", "yeh bahut mehenga hai",
        "ye bahut mehenga hai", "bohot mehenga", "bahut mehenga",
        "zyada mehenga", "itna mehnga nahi chahiye",
        "budget mein nahi hai", "budget nahi hai",
        "hamare budget ke bahar hai", "afford nahi kar sakte",
        "itna paisa nahi hai", "price kam karo",
        "discount milega kya", "koi discount hai kya",
        "price thoda kam karo", "sasta option hai kya",
        "kuch sasta chahiye", "rate bahut zyada hai",
        "bahut zyada charge kar rahe ho",
        "itna expensive nahi chahiye",
    ],

    # ── Not Interested ────────────────────────────────────────────────────────
    "not_interested": [
        # English — short forms first
        "not interested",
        "i'm not interested", "i am not interested",
        "we are not interested", "we're not interested",
        "not interested at all", "not really interested",
        "i don't need this", "i do not need this",
        "we don't need this", "we do not need this",
        "i don't want it", "i do not want it", "we don't want it",
        "no thank you", "no thanks", "not for me", "not for us",
        "this is not something i need",
        "this is not what i am looking for",
        "this doesn't work for me", "this does not work for us",
        "it's not relevant to us", "it is not relevant",
        "not relevant for our business",
        "please remove my number", "remove me from your list",
        "don't call me again", "do not call again",
        "please stop calling", "stop calling me",
        "i want to be removed", "take me off your list",
        "not looking for this", "not looking to buy",
        "not in the market for this",
        "we already decided not to go ahead",
        "we have decided against it", "we are not going ahead",
        "i'm not in", "im not interested",
        "not in interested", "i am not in interested",
        # Hindi / Hinglish
        "mujhe nahi chahiye", "hume nahi chahiye",
        "mera koi interest nahi", "interested nahi hoon",
        "interested nahi hai", "koi zaroorat nahi",
        "zaroorat nahi hai mujhe", "mat call karo",
        "dobara call mat karo", "mujhe nahi lena",
        "nahi lena mujhe", "hum nahi lenge",
        "kaam nahi aayega", "relevant nahi hai hamare liye",
    ],

    # ── Already Have ──────────────────────────────────────────────────────────
    "already_have": [
        # English
        "we already have this", "i already have it",
        "already using something similar",
        "we already use a similar product",
        "we already have a solution", "i already have a solution",
        "we have something in place",
        "already working with someone",
        "already working with another company",
        "already have a vendor", "already have a provider",
        "we are already with another provider",
        "using another company for this", "using a competitor",
        "we use a different service", "already signed with someone else",
        "already contracted with another",
        "recently purchased something similar",
        "just bought something like this",
        "we made a purchase already", "went with a different company",
        "went with someone else", "chose another option",
        "we chose a different vendor", "tied up with another provider",
        "committed to another vendor", "already committed",
        "in a contract with someone else", "currently under contract",
        # Hindi / Hinglish
        "hamare paas already hai", "ye pehle se hai hamare paas",
        "already le rakha hai", "kisi aur se le rakha hai",
        "dusri company ke saath hain", "already kisi aur ke saath hain",
        "aur kisi se le liya", "pehle se kisi aur se kaam kar rahe hain",
    ],

    # ── Callback / Too Busy ───────────────────────────────────────────────────
    "callback": [
        # English
        "call me later", "call me back later", "please call back",
        "can you call back", "call back tomorrow", "call me tomorrow",
        "try me tomorrow", "call in the evening", "call me in the morning",
        "i am busy right now", "i'm busy right now",
        "not a good time right now", "this is not a good time",
        "bad time to talk", "not a great time",
        "can we talk later", "can we speak later",
        "let's talk later", "let us talk later",
        "i will call you back", "i'll call you back",
        "i'll get back to you", "i will get back to you",
        "reach me after", "try after some time", "try again later",
        "i'm in a meeting", "i am in a meeting",
        "currently in a meeting", "i'm driving", "i am driving right now",
        "i'm travelling", "i am travelling",
        "not free right now", "i'm not free at the moment",
        "catch me later", "maybe some other time",
        "some other time would be better",
        # Hindi / Hinglish
        "baad mein call karo", "abhi busy hoon",
        "abhi time nahi hai", "baad mein baat karte hain",
        "kal call karo", "thodi der baad call karo",
        "abhi meeting mein hoon", "main drive kar raha hoon",
        "main travel kar raha hoon", "baad mein baat karenge",
        "kuch time baad call karo", "sham ko call karo",
        "subah call karo",
    ],

    # ── Doubt / Trust Issues ──────────────────────────────────────────────────
    "doubt": [
        # English
        "how do i know this is real", "how do i know you are genuine",
        "this sounds like a scam", "this could be a scam",
        "is this a scam", "sounds too good to be true",
        "this is too good to be true",
        "i don't trust this", "i do not trust this",
        "i am not sure i can trust you", "how can i trust you",
        "i am not sure about this", "i'm not sure about this",
        "not sure if this is genuine", "how do i verify this",
        "can i verify this", "can you prove this",
        "i need proof", "can i see some proof",
        "are you a registered company", "is your company registered",
        "are you certified", "is this certified",
        "do you have certification", "what are your credentials",
        "can i see your credentials", "is this legitimate",
        "is this legit", "are you legit",
        "i have heard bad reviews", "i have seen bad reviews",
        "i read some bad reviews", "people say bad things about you",
        "not sure about the quality", "i am skeptical",
        "i am doubtful", "this seems suspicious", "seems fishy",
        # Hindi / Hinglish
        "yeh scam lagta hai", "ye fraud lagta hai",
        "fake lagta hai", "mujhe vishwas nahi",
        "trust nahi hai", "kaise bharosa karoon",
        "proof chahiye", "koi proof hai kya",
        "registered company hai kya", "genuine hai kya ye",
        "sach mein kaam karta hai kya", "koi certificate hai kya",
        "log keh rahe hain bura hai", "bahut suspicious lagta hai",
    ],
}


# ══════════════════════════════════════════════════════════════════════════════
# QUESTION INDICATORS
# ══════════════════════════════════════════════════════════════════════════════

QUESTION_PHRASES = [
    # English
    "what is", "what are", "what was", "what does", "what do",
    "when is", "when are", "when does", "when do", "when will",
    "where is", "where are", "where can",
    "who is", "who are",
    "how much", "how many", "how do", "how does", "how can", "how long",
    "why is", "why does", "why do",
    "which is", "which are",
    "can you tell me", "could you tell me",
    "can you explain", "could you explain",
    "do you have", "does it have",
    "is there", "are there",
    "tell me about", "tell me more",
    "i want to know", "i would like to know", "i'd like to know",
    "i want to understand",
    "give me information", "give me details",
    "what about", "how about",
    "please explain", "please tell me",
    "i have a question",
    "i need information",
    "i need details",
    "can i get information",
    "what's the", "what is the",
    "do you offer", "do you provide",
    "is it available", "are you available",
    # Hindi / Hinglish question starters
    "kya hai", "kya hota hai", "kya hoti hai",
    "kitna hai", "kitni hai", "kitne hain",
    "kab hai", "kab hoga", "kab milega",
    "kahan hai", "kahan milega",
    "kaun hai", "kaun hota hai",
    "kaise kaam karta hai", "kaise milega", "kaise hoga",
    "kyun hai", "kyun hota hai",
    "mujhe batao", "bata sakte ho",
    "kuch batao", "jankari chahiye",
    "details chahiye", "samjhao",
    "kya aap bata sakte hain",
]


# ══════════════════════════════════════════════════════════════════════════════
# NORMALIZER
# ══════════════════════════════════════════════════════════════════════════════

def _normalize(text: str) -> str:
    """Lowercase, remove punctuation, collapse spaces."""
    text = text.lower().strip()
    # BUG FIX: Remove apostrophes entirely so "it's" and "its" match correctly
    text = text.replace("'", "").replace("’", "")
    text = re.sub(r"[^\w\s]", " ", text)
    text = re.sub(r"\s+", " ", text)
    return text.strip()


# ── Pre-normalize ALL patterns once at module load ────────────────────────────
_NORMALIZED_OBJECTIONS: dict[str, list[str]] = {
    obj_type: [_normalize(p) for p in phrases]
    for obj_type, phrases in OBJECTION_PATTERNS.items()
}

_NORMALIZED_QUESTIONS: list[str] = [_normalize(p) for p in QUESTION_PHRASES]


# ══════════════════════════════════════════════════════════════════════════════
# CLASSIFIER HELPERS
# ══════════════════════════════════════════════════════════════════════════════

def _objection_score(text: str) -> Tuple[str, int]:
    best_type  = ""
    best_score = 0
    for obj_type, phrases in _NORMALIZED_OBJECTIONS.items():
        hits = sum(1 for phrase in phrases if phrase in text)
        if hits > best_score:
            best_score = hits
            best_type  = obj_type
    return best_type, best_score


def _question_score(text: str) -> int:
    return sum(1 for phrase in _NORMALIZED_QUESTIONS if phrase in text)


# ══════════════════════════════════════════════════════════════════════════════
# MAIN DETECTOR
# ══════════════════════════════════════════════════════════════════════════════

def detect_intent(text: str) -> Tuple[str, str, float]:
    """
    Detect intent from user speech.

    Returns:
        (intent, objection_type, confidence)
    """
    normalized = _normalize(text)

    obj_type, obj_score = _objection_score(normalized)
    q_score             = _question_score(normalized)

    has_question_mark = "?" in text

    logger.info(
        f"[INTENT] obj_score={obj_score} ({obj_type}), "
        f"q_score={q_score}, has_?={has_question_mark} | '{text}'"
    )

    # Clear objection with no question mark
    if obj_score >= 1 and not has_question_mark:
        confidence = min(0.65 + (obj_score * 0.15), 1.0)
        logger.info(f"[INTENT] → OBJECTION | type={obj_type} | conf={confidence:.2f}")
        return ("objection", obj_type, confidence)

    # Objection + question mark — price type is still an objection
    if obj_score >= 1 and has_question_mark:
        if obj_type == "price":
            confidence = 0.75
            logger.info(f"[INTENT] → OBJECTION (price question) | conf={confidence:.2f}")
            return ("objection", obj_type, confidence)

    # Clear question
    if q_score >= 1 or has_question_mark:
        confidence = min(0.55 + (q_score * 0.15), 1.0)
        logger.info(f"[INTENT] → QUESTION | conf={confidence:.2f}")
        return ("question", "", confidence)

    # Default — treat as question
    logger.info(f"[INTENT] → DEFAULT QUESTION | conf=0.40")
    return ("question", "", 0.40)