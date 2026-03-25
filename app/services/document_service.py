"""
app/services/document_service.py
Document processing, chunking, and enhanced answer generation
Now with embedding similarity + mini LLM pipeline + performance tracking
"""

import os
import re
import uuid
import logging
import asyncio
from pathlib import Path
from typing import Tuple, List, Dict

from app.core.config import settings
from app.core.session_store import DocumentRecord, store
from app.core.performance import performance_tracker, track_performance
from app.services.embedding_service import embedding_service
from app.services.mini_llm_service import mini_llm_service

logger = logging.getLogger(__name__)
Path(settings.UPLOAD_DIR).mkdir(parents=True, exist_ok=True)

# ── Stopwords ─────────────────────────────────────────────────────────────────
STOPWORDS = {
    "the","is","are","was","were","be","been","have","has","had",
    "do","does","did","will","would","could","should","may","might",
    "a","an","and","or","but","in","on","at","to","for","of","with",
    "by","from","as","this","that","these","those","it","its",
    "i","we","you","he","she","they","not","no","so","if","then",
    "any","which","where","what","how","when","who","why","please",
    "tell","me","about","can","could","give","know","us","our",
}

SECTION_HINTS = {
    "location":   ["office", "headquarter", "address", "located", "city", "bangalore", "delhi", "mumbai", "floor", "sector", "plot", "noida", "garden", "rajouri", "uttar pradesh", "branch"],
    "price":      ["cost", "price", "rupees", "fee", "fees", "plan", "basic", "professional", "enterprise", "charge", "charges", "expensive", "affordable", "consultation", "payment"],
    "contact":    ["phone", "email", "support", "number", "helpline", "call", "toll", "reception", "appointment", "booking", "online", "mobile", "contact"],
    "founder":    ["founded", "ceo", "founder", "leadership", "head", "established", "team", "staff", "doctors", "employees", "created"],
    "product":    ["product", "software", "service", "solution", "platform", "system", "application"],
    "hiring":     ["job", "career", "hiring", "position", "apply", "vacancy", "hr", "resume", "employment"],
    "timing":     ["time", "hours", "open", "close", "monday", "friday", "saturday", "sunday", "am", "pm", "opd", "daily", "weekly", "schedule", "operating"],
    "refund":     ["refund", "cancel", "trial", "free", "policy", "cancellation", "guarantee"],
    "client":     ["client", "customer", "users", "patients", "serves", "serving"],
    "service":    ["service", "department", "specialty", "specialization", "provide", "offer", "available", "facilities", "features"],
    "emergency":  ["emergency", "24", "hours", "helpline", "ambulance", "urgent", "critical", "immediate", "support"],
    "insurance":  ["insurance", "cashless", "policy", "emi", "payment", "upi", "card", "coverage", "accepted"],
    "package":    ["package", "checkup", "health", "basic", "premium", "advanced", "complete", "plan", "offer"],
    "overview":   ["overview", "guide", "information", "about", "introduction", "description", "details"],
}


# ── Stemmer ───────────────────────────────────────────────────────────────────

def _stem(word: str) -> str:
    if len(word) < 4:
        return word
    for suffix, replacement in [
        ("tion","t"),("portions","t"),("ing",""),
        ("ies","y"),("ied","y"),("es",""),("s",""),
        ("ed",""),("er",""),("ly",""),
    ]:
        if word.endswith(suffix) and len(word)-len(suffix) >= 3:
            return word[:-len(suffix)] + replacement
    return word


def _tok_stem(text: str) -> List[str]:
    words   = re.findall(r'\b[a-zA-Z0-9]{2,}\b', text.lower())
    base    = [w for w in words if w not in STOPWORDS]
    stemmed = set(base)
    for w in base:
        stemmed.add(_stem(w))
    
    # FIXED: Add compound phrase handling for common business/technical terms
    phrases = []
    text_lower = text.lower()
    
    # Common compound terms that should be treated as single units
    compound_terms = [
        "health care", "primary care", "emergency room", "urgent care",
        "medical center", "health clinic", "customer service", "tech support",
        "reception number", "emergency helpline", "appointment booking",
        "online booking", "consultation fee", "specialist consultation",
        "general physician", "multi specialty", "cashless treatment"
    ]
    
    for term in compound_terms:
        if term in text_lower:
            phrases.extend(term.split())
            # Also add the full term as a single token
            phrases.append(term.replace(" ", ""))
    
    # Add individual words from phrases
    stemmed.update([_stem(p) for p in phrases if len(p) >= 2])
    stemmed.update(phrases)
    
    return list(stemmed)


# ── Text extraction ───────────────────────────────────────────────────────────

async def extract_text(file_path: str, filename: str) -> str:
    ext = Path(filename).suffix.lower()
    if ext == ".pdf":                    return _pdf(file_path)
    elif ext == ".docx":                 return _docx(file_path)
    elif ext in (".txt", ".md", ".csv"): return _plain(file_path)
    raise ValueError(f"Unsupported: {ext}")


def _pdf(path):
    import pdfplumber
    parts = []
    with pdfplumber.open(path) as pdf:
        for page in pdf.pages:
            t = page.extract_text()
            if t: parts.append(t)
    return "\n".join(parts)


def _docx(path):
    from docx import Document
    doc = Document(path)
    return "\n".join(p.text for p in doc.paragraphs if p.text.strip())


def _plain(path):
    with open(path, "r", encoding="utf-8", errors="replace") as f:
        return f.read()


# ── Document registration ─────────────────────────────────────────────────────

async def register_document(file_bytes: bytes, filename: str) -> DocumentRecord:
    doc_id    = str(uuid.uuid4())
    file_path = os.path.join(settings.UPLOAD_DIR, f"{doc_id}_{filename}")

    with open(file_path, "wb") as f:
        f.write(file_bytes)

    try:
        text = await extract_text(file_path, filename)
    finally:
        try: os.remove(file_path)
        except: pass

    record = DocumentRecord(doc_id=doc_id, filename=filename, text=text, word_count=len(text.split()), preview=text[:400])
    store.save_doc(record)

    from app.services.rag_service import build_index
    build_index(doc_id, text)
    return record


# ── Section-aware search ──────────────────────────────────────────────────────

def _get_section_for_question(question: str, doc_text: str) -> str:
    q_lower  = question.lower()
    q_tokens = set(_tok_stem(question))

    # FIXED: Better section splitting for any document type
    sections = []
    
    # Try common section patterns first
    common_patterns = [
        r'\n(?=[A-Z][A-Za-z\s]*\s*(Services|Department|Facilities|Features)[\s:\n])',
        r'\n(?=[A-Z][A-Za-z\s]*\s*(Overview|Information|Guide|About|Introduction)[\s:\n])',
        r'\n(?=[A-Z][A-Za-z\s]*\s*(Location|Address|Contact)[\s:\n])',
        r'\n(?=[A-Z][A-Za-z\s]*\s+(Timing|Hours|Schedule|Operating)[\s:\n])',
        r'\n(?=[A-Z][A-Za-z\s]*\s+(Team|Staff|Employees|Doctors)[\s:\n])',
        r'\n(?=[A-Z][A-Za-z\s]*\s+(Emergency|Urgent|Support)[\s:\n])',
        r'\n(?=[A-Z][A-Za-z\s]*\s+(Insurance|Payment|Coverage|Billing)[\s:\n])',
        r'\n(?=[A-Z][A-Za-z\s]*\s*(Package|Plan|Offer|Pricing)[\s:\n])',
    ]
    
    for pattern in common_patterns:
        sections = re.split(pattern, doc_text)
        if len(sections) > 1:
            break
    
    # Fallback to generic section splitting
    if len(sections) <= 1:
        sections = re.split(r'\n(?=[A-Z][A-Za-z\s]+:\n)', doc_text)
    if len(sections) <= 1:
        sections = re.split(r'\n{2,}', doc_text)

    best_section, best_score = "", 0

    for section in sections:
        if len(section) < 30: continue
        s_tokens   = set(_tok_stem(section))
        overlap    = len(q_tokens & s_tokens)
        hint_boost = 0

        # FIXED: Enhanced hint matching for any document type
        for hint_key, hint_words in SECTION_HINTS.items():
            if hint_key in q_lower:
                # Boost for exact phrase matches
                if hint_key == "overview" and any(word in q_lower for word in ["what is", "about", "information"]):
                    if any(word in section.lower() for word in ["overview", "guide", "information", "about"]):
                        hint_boost += 5  # Strong boost for overview matches
                
                # Boost for individual hint words
                hint_boost += sum(2 for hw in hint_words if hw in section.lower())
        
        # Additional boost for section headings that match question intent
        lines = section.split('\n')
        if lines:
            first_line = lines[0].strip().lower()
            if any(token in first_line for token in q_tokens):
                hint_boost += 3

        score = overlap + hint_boost
        if score > best_score:
            best_score, best_section = score, section

    return best_section if best_score >= 1 else ""


# ── Keyword search ────────────────────────────────────────────────────────────

def _keyword_search(text: str, question: str) -> Tuple[str, float]:
    q_tokens = _tok_stem(question)
    if not q_tokens: return ("", 0.0)

    # FIXED: Better sentence splitting and prioritization
    sentences = re.split(r'(?<=[.!?])\s+', text)
    lines = text.split("\n")
    
    # Prioritize complete sentences over fragments
    candidates = []
    
    # Add complete sentences first
    for s in sentences:
        s_clean = s.strip()
        if len(s_clean) > 15:  # Lower threshold to catch more sentences
            candidates.append(s_clean)
    
    # Add individual lines that might be complete thoughts
    for l in lines:
        l_clean = l.strip()
        if len(l_clean) > 15 and l_clean not in candidates:
            # Check if it's likely a complete line (has punctuation or ends with common words)
            if (re.search(r'[.!?]$', l_clean) or 
                any(l_clean.endswith(word) for word in ['clinic', 'center', 'care', 'services', 'department', 'number', 'email', 'members', 'doctors', 'patients', 'daily', 'hours', 'timing'])):
                candidates.append(l_clean)
    
    # Remove duplicates while preserving order
    seen = set()
    unique_candidates = []
    for c in candidates:
        normalized = " ".join(c.lower().split())
        if normalized not in seen:
            seen.add(normalized)
            unique_candidates.append(c)
    
    # Add more variety by including shorter meaningful sentences
    for l in lines:
        l_clean = l.strip()
        if len(l_clean) > 10 and l_clean not in unique_candidates:
            if any(keyword in l_clean.lower() for keyword in ['timing', 'hours', 'am', 'pm', 'specialist', 'department', 'appointment', 'book']):
                unique_candidates.append(l_clean)
    
    scored = []
    for s in unique_candidates:
        s_tok  = set(_tok_stem(s))
        hits   = sum(1 for t in q_tokens if t in s_tok)
        
        # FIXED: Better scoring with compound phrase matching
        base_score = hits / max(len(q_tokens), 1)
        
        # Boost for complete sentences (ending with punctuation)
        if re.search(r'[.!?]$', s):
            base_score *= 1.2
        
        # Boost for domain-specific terms (generic)
        if any(term in s.lower() for term in ['clinic', 'center', 'care', 'services', 'department', 'company', 'organization', 'business']):
            base_score *= 1.1
        
        scored.append((s, base_score, hits))

    scored.sort(key=lambda x: x[1], reverse=True)
    if not scored: return ("", 0.0)

    best_score, best_hits = scored[0][1], scored[0][2]
    if best_hits < 1 or best_score < 0.08: # Slightly lower threshold
        return ("", 0.0)

    # FIXED: More precise answer selection based on question type
    question_lower = question.lower()
    
    # For "What is X?" questions, look for definition/description patterns
    if "what is" in question_lower:
        for s, sc, h in scored:
            s_lower = s.lower()
            if any(phrase in s_lower for phrase in ["is a", "is an", "is the", "provides", "offers", "established", "created"]):
                return (s.strip(), round(sc, 2))
        # For "brief about" or similar queries, also look for overview information
        if any(word in question_lower for word in ["brief", "about", "tell me about"]):
            for s, sc, h in scored:
                s_lower = s.lower()
                if any(word in s_lower for word in ["overview", "guide", "information", "established", "multi-specialty", "clinic"]):
                    return (s.strip(), round(sc, 2))
    
    # For number/count questions, prioritize sentences with numbers
    if any(word in question_lower for word in ["how many", "how much", "number of", "count", "total"]):
        for s, sc, h in scored:
            s_lower = s.lower()
            # Look for specific number patterns that answer the question
            if re.search(r'\d+', s_lower):  # Contains numbers
                # For "how many doctors" specifically look for doctor-related sentences with numbers
                if "doctor" in question_lower and "doctor" in s_lower:
                    return (s.strip(), round(sc, 2))
                # For other count questions, just return any sentence with numbers
                elif "doctor" not in question_lower:
                    return (s.strip(), round(sc, 2))
    
    # For contact questions, prioritize sentences with contact info
    if any(word in question_lower for word in ["number", "email", "phone", "contact", "reception"]):
        for s, sc, h in scored:
            s_lower = s.lower()
            # For emergency number queries, prioritize emergency helpline
            if "emergency" in question_lower and any(word in question_lower for word in ["number", "phone"]):
                if "emergency" in s_lower and any(pattern in s_lower for pattern in ["helpline", "011-", "phone"]):
                    phone_match = re.search(r'(011-\d+-\d+)', s_lower)
                    if phone_match:
                        return (f"The emergency helpline is {phone_match.group(1)}", round(sc, 2))
            # For regular reception/number queries
            elif any(word in question_lower for word in ["number", "phone", "reception"]):
                if any(pattern in s_lower for pattern in ["011-", "phone", "mobile", "helpline"]):
                    # Extract just phone number part
                    phone_match = re.search(r'(011-\d+-\d+)', s_lower)
                    if phone_match:
                        return (f"The phone number is {phone_match.group(1)}", round(sc, 2))
                    return (s.strip(), round(sc, 2))
            # For email queries
            elif "email" in question_lower:
                if any(pattern in s_lower for pattern in ["@", ".com", "email"]):
                    email_match = re.search(r'[\w\.-]+@[\w\.-]+\.\w+', s_lower)
                    if email_match:
                        return (f"The email is {email_match.group(0)}", round(sc, 2))
                    return (s.strip(), round(sc, 2))
            # General contact queries
            elif any(pattern in s_lower for pattern in ["@", ".com", "011-", "phone", "email", "mobile"]):
                return (s.strip(), round(sc, 2))
    
    # For location questions, prioritize sentences with addresses
    if any(word in question_lower for word in ["located", "location", "address", "where"]):
        for s, sc, h in scored:
            s_lower = s.lower()
            # For emergency branch queries, prioritize emergency branch address
            if "emergency" in question_lower and "branch" in question_lower:
                if "emergency" in s_lower and "branch" in s_lower:
                    return (s.strip(), round(sc, 2))
            # For regular location queries
            elif any(pattern in s_lower for pattern in ["plot", "sector", "noida", "delhi", "address", "building"]):
                return (s.strip(), round(sc, 2))
    
    # For services questions, prioritize sentences with service descriptions
    if "service" in question_lower:
        for s, sc, h in scored:
            s_lower = s.lower()
            if any(word in s_lower for word in ["provides", "offers", "departments", "facilities", "features"]):
                # Return complete service description
                return (s.strip(), round(sc, 2))
    
    # For timing questions, prioritize sentences with time information
    if any(word in question_lower for word in ["timing", "hours", "time", "schedule", "open", "close"]):
        for s, sc, h in scored:
            s_lower = s.lower()
            # Look for specific time patterns
            if any(pattern in s_lower for pattern in ["am", "pm", ":", "monday", "sunday", "daily", "weekly"]):
                # Prioritize sentences that contain both time and day/hour information
                if any(time_word in s_lower for time_word in ["am", "pm", ":", "hours"]):
                    return (s.strip(), round(sc, 2))
        # If no specific timing sentence found, return the first time-related sentence
        for s, sc, h in scored:
            s_lower = s.lower()
            if any(pattern in s_lower for pattern in ["am", "pm", ":", "monday", "sunday", "daily", "weekly"]):
                return (s.strip(), round(sc, 2))
    
    # For fee/price questions, prioritize sentences with cost information
    if any(word in question_lower for word in ["fee", "fees", "cost", "price", "charge", "rupees", "payment"]):
        for s, sc, h in scored:
            s_lower = s.lower()
            if any(pattern in s_lower for pattern in ["rs.", "rupees", "cost", "fee", "charge", "$"]):
                # For fee queries, return complete sentence about fees
                if "consultation" in question_lower or "fee" in question_lower:
                    return (s.strip(), round(sc, 2))
                return (s.strip(), round(sc, 2))
    
    # For packages questions, prioritize sentences with package/pricing info
    if "package" in question_lower:
        for s, sc, h in scored:
            s_lower = s.lower()
            if any(word in s_lower for word in ["package", "plan", "checkup", "premium", "basic"]):
                # But only if it's actually about packages, not brief/overview queries
                if not any(word in question_lower for word in ["brief", "about", "tell me"]):
                    return (s.strip(), round(sc, 2))
    
    # Default: take top 2 best matching and combine them intelligently
    top_candidates = [s for s, sc, h in scored if sc >= (best_score * 0.6) and h >= 1]
    
    if not top_candidates:
        # Fallback: return the best scoring sentence even if below threshold
        if scored:
            return (scored[0][0].strip(), round(scored[0][1], 2))
        return ("", 0.0)
    
    # Build answer from best candidates
    answer_parts = []
    for i, s in enumerate(top_candidates[:2]):  # Top 2 best matches
        s_norm = re.sub(r'\s+', ' ', s.strip())
        
        # Avoid redundant information
        if i == 0:
            answer_parts.append(s_norm)
        else:
            # Check if this adds new information
            first_words = answer_parts[0].split()[:5]
            if not any(word in s_norm.lower().split() for word in [w.lower() for w in first_words]):
                answer_parts.append(s_norm)
    
    final_answer = " ".join(answer_parts)
    
    # Ensure answer ends properly
    if not final_answer.endswith(('.', '!', '?')):
        final_answer += '.'
    
    return (final_answer, round(best_score, 2))


# ── Main pipeline ─────────────────────────────────────────────────────────────

@track_performance("find_answer")
def find_answer(doc_id: str, question: str, context: str = "") -> Tuple[str, float, bool]:
    """
    NEW: Embedding similarity + Mini LLM pipeline
    OLD: Cache → RAG → Keyword search pipeline
    """
    
    record = store.get_doc(doc_id)
    
    if not record:
        return ("Document not found.", 0.0, False)

    # 1. Global & Doc Cache (keep existing logic)
    from app.core.qa_cache import find_cached_answer, find_global_answer
    global_hit = find_global_answer(question)
    
    if global_hit: 
        return (global_hit, 1.0, True)

    cached = find_cached_answer(doc_id, question)
    if cached: 
        return (cached, 1.0, True)

    # 2. NEW: Embedding similarity search
    try:
        # Search for similar chunks using embeddings
        similar_chunks = embedding_service.search_similar(doc_id, question, top_k=8)  # More chunks
        
        if not similar_chunks:
            logger.warning(f"[EMBEDDING] No similar chunks found for: {question}")
            return ("I couldn't find relevant information in the document.", 0.0, False)
        
        # Filter chunks with minimum similarity threshold
        relevant_chunks = [chunk for chunk in similar_chunks if chunk.get('similarity_score', 0) > 0.05]  # Very low threshold
        
        if not relevant_chunks:
            logger.warning(f"[EMBEDDING] No chunks above similarity threshold for: {question}")
            return ("I couldn't find relevant information in the document.", 0.0, False)
        
        # 3. NEW: Mini LLM answer generation
        try:
            # Generate answer using mini LLM (synchronous)
            result = mini_llm_service.generate_answer(question, relevant_chunks, context)
            
            # Handle different return formats from mini LLM
            if isinstance(result, tuple) and len(result) >= 3:
                answer, confidence, is_answered = result[0], result[1], result[2]
            elif isinstance(result, tuple) and len(result) == 2:
                answer, confidence = result
                is_answered = confidence > 0.1
            else:
                answer = str(result) if result else "I couldn't generate an answer."
                confidence = 0.0
                is_answered = False
            
            if answer and confidence > 0.2:
                logger.info(f"[EMBEDDING+LLM] Generated answer with confidence: {confidence:.2f}")
                return (answer, confidence, True)
            else:
                return (answer, confidence, is_answered)
                
        except Exception as e:
            logger.error(f"[EMBEDDING+LLM] Error in mini LLM: {e}")
            # Fallback to keyword search as backup
            from app.services.rag_service import get_context as rag_get_context
            rag_ctx = rag_get_context(doc_id, question, top_k=3)
            if not rag_ctx.strip():
                rag_ctx = _get_section_for_question(question, record.text)
            
            answer, conf = _keyword_search(rag_ctx if rag_ctx.strip() else record.text, question)
            if answer and conf >= 0.10:
                return (answer, conf, True)
            else:
                return (answer, conf, False)
                
    except Exception as e:
        logger.error(f"[EMBEDDING] Error in embedding search: {e}")
        # Fallback to original keyword search
        from app.services.rag_service import get_context as rag_get_context
        rag_ctx = rag_get_context(doc_id, question, top_k=3)
        if not rag_ctx.strip():
            rag_ctx = _get_section_for_question(question, record.text)
        
        answer, conf = _keyword_search(rag_ctx if rag_ctx.strip() else record.text, question)
        if answer and conf >= 0.10:
            return (answer, conf, True)
        else:
            return ("I'm sorry, I could not find information about that in the document.", 0.0, False)