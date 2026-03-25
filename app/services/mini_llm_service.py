"""
app/services/mini_llm_service.py
Mini LLM for generating answers from retrieved document chunks
"""

import logging
from typing import List, Dict, Optional, Tuple

from app.core.config import settings
from app.services.groq_service import answer_from_context
from app.core.performance import performance_tracker, track_performance

logger = logging.getLogger(__name__)

class MiniLLMService:
    def __init__(self):
        self.max_context_length = 4000  # Conservative limit for mini LLM
        self.max_retrieved_chunks = 5  # Top chunks to consider
        
    @track_performance("mini_llm_generation")
    def generate_answer(self, query: str, relevant_chunks: List[Dict], context: str = "") -> Tuple[str, float]:
        """Generate answer using mini LLM from retrieved chunks"""
        
        if not relevant_chunks:
            return ("I couldn't find relevant information in the document.", 0.0)
        
        # Prepare context from chunks
        chunk_context = self._prepare_chunk_context(relevant_chunks)
        
        # Try Groq first, then fallback to simple extraction
        try:
            from app.core.config import settings
            
            if settings.GROQ_API_KEY:
                # Generate answer using Groq (as mini LLM)
                answer, is_answered = answer_from_context(query, chunk_context, context)
                
                if answer and is_answered:
                    confidence = self._calculate_confidence(answer, relevant_chunks)
                    logger.info(f"[MINI-LLM] Generated answer with confidence: {confidence:.2f}")
                    return (answer.strip(), confidence, True)  # Return 3 values
            else:
                return ("I couldn't generate a proper answer from the document.", 0.0, False)  # Return 3 values
            
            logger.info("[MINI-LLM] Using fallback extraction (no Groq API)")
            return self._fallback_answer_extraction(query, relevant_chunks)
                
        except Exception as e:
            logger.error(f"[MINI-LLM] Error generating answer: {e}")
            return self._fallback_answer_extraction(query, relevant_chunks)
    
    def _fallback_answer_extraction(self, query: str, relevant_chunks: List[Dict]) -> Tuple[str, float, bool]:
        """Enhanced fallback answer extraction with better logic"""
        
        if not relevant_chunks:
            return ("I couldn't find relevant information in the document.", 0.0, False)
        
        query_lower = query.lower()
        
        # Enhanced keyword detection
        question_type = None
        keywords = []
        
        if any(word in query_lower for word in ['where', 'location', 'located', 'address', 'office']):
            question_type = 'location'
            keywords = ['address', 'located', 'location', 'office', 'plot', 'sector', 'noida', 'delhi', 'bangalore', 'building']
            
        elif any(word in query_lower for word in ['phone', 'number', 'contact', 'call', 'emergency', 'reception', 'mobile']):
            question_type = 'contact'
            keywords = ['phone', 'number', 'contact', 'call', 'emergency', 'reception', '+91', 'mobile', 'tel']
            
        elif any(word in query_lower for word in ['price', 'cost', 'fee', 'charges', 'rupees', 'rs', '₹', 'plan']):
            question_type = 'price'
            keywords = ['price', 'cost', 'fee', 'charges', 'rupees', 'rs', '₹', 'plan', 'amount']
            
        elif any(word in query_lower for word in ['service', 'services', 'facility', 'facilities', 'provide', 'offer']):
            question_type = 'services'
            keywords = ['service', 'services', 'facility', 'facilities', 'provide', 'offers', 'available']
            
        elif any(word in query_lower for word in ['who', 'identity', 'name', 'assistant']):
            question_type = 'identity'
            keywords = ['assistant', 'ai', 'voice', 'help', 'answer']
            
        elif any(word in query_lower for word in ['doctor', 'doctors', 'physician', 'medical', 'staff']):
            question_type = 'doctors'
            keywords = ['doctor', 'doctors', 'physician', 'medical', 'staff', 'team', 'chief']
        
        # Search through chunks for best match
        best_answer = ""
        best_score = 0.0
        
        for chunk in relevant_chunks[:5]:  # Check top 5 chunks
            chunk_text = chunk.get('text', '')
            chunk_lower = chunk_text.lower()
            similarity = chunk.get('similarity_score', 0)
            
            # Score based on keyword matches
            keyword_matches = sum(1 for keyword in keywords if keyword in chunk_lower)
            chunk_score = similarity + (keyword_matches * 0.2)
            
            if chunk_score > best_score:
                # Extract specific information based on question type
                if question_type == 'contact':
                    import re
                    phone_match = re.search(r'(\+91[-\s]?|0)?[6-9]\d{9}', chunk_text)
                    if phone_match:
                        best_answer = f"The contact number is {phone_match.group()}"
                    else:
                        # Look for any contact-related sentence
                        sentences = chunk_text.split('.')
                        for sentence in sentences:
                            if any(word in sentence.lower() for word in keywords):
                                best_answer = sentence.strip()
                                break
                                
                elif question_type == 'location':
                    sentences = chunk_text.split('.')
                    for sentence in sentences:
                        if any(word in sentence.lower() for word in keywords):
                            best_answer = sentence.strip()
                            break
                            
                elif question_type == 'price':
                    sentences = chunk_text.split('.')
                    for sentence in sentences:
                        if any(word in sentence.lower() for word in keywords):
                            best_answer = sentence.strip()
                            break
                            
                elif question_type == 'services':
                    sentences = chunk_text.split('.')
                    service_sentences = []
                    for sentence in sentences:
                        if any(word in sentence.lower() for word in keywords):
                            service_sentences.append(sentence.strip())
                    if service_sentences:
                        best_answer = ". ".join(service_sentences[:2])  # Top 2 services
                        
                elif question_type == 'identity':
                    best_answer = "I am an AI voice assistant. I can answer your questions based on the information provided in the document."
                    
                elif question_type == 'doctors':
                    sentences = chunk_text.split('.')
                    for sentence in sentences:
                        if any(word in sentence.lower() for word in keywords):
                            best_answer = sentence.strip()
                            break
                
                else:
                    # Generic: return most relevant sentence
                    sentences = chunk_text.split('.')
                    for sentence in sentences:
                        if len(sentence.strip()) > 15:
                            best_answer = sentence.strip()
                            break
                
                best_score = chunk_score
        
        if best_answer:
            return (best_answer, min(best_score, 0.9), True)
        
        # Final fallback: return most relevant chunk's first sentence
        if relevant_chunks:
            best_chunk = max(relevant_chunks, key=lambda x: x.get('similarity_score', 0))
            chunk_text = best_chunk.get('text', '')
            sentences = chunk_text.split('.')
            for sentence in sentences:
                if len(sentence.strip()) > 15:
                    return (sentence.strip(), best_chunk.get('similarity_score', 0.3), True)
        
        return ("I found relevant information but couldn't extract a specific answer.", 0.1, False)
    
    def _prepare_chunk_context(self, chunks: List[Dict]) -> str:
        """Prepare context from retrieved chunks"""
        context_parts = []
        
        for i, chunk in enumerate(chunks[:self.max_retrieved_chunks]):
            similarity = chunk.get('similarity_score', 0)
            heading = chunk.get('heading', 'General')
            text = chunk.get('text', '')
            
            context_parts.append(
                f"[Chunk {i+1} - {heading} (Similarity: {similarity:.2f})]\n"
                f"{text}\n"
            )
        
        return "\n".join(context_parts)
    
    def _build_answer_prompt(self, query: str, chunk_context: str, conversation_context: str = "") -> str:
        """Build prompt for mini LLM answer generation"""
        
        # This is now handled by the existing answer_from_context function
        # Just return the chunk context for the existing function to use
        return chunk_context
    
    def _calculate_confidence(self, answer: str, chunks: List[Dict]) -> float:
        """Calculate confidence based on chunk similarity and answer quality"""
        if not chunks:
            return 0.0
        
        # Base confidence from average similarity
        avg_similarity = sum(chunk.get('similarity_score', 0) for chunk in chunks) / len(chunks)
        
        # Adjust based on answer length and quality
        answer_length = len(answer.split())
        if answer_length < 5:
            return max(0.1, avg_similarity * 0.5)
        elif answer_length > 100:
            return min(0.9, avg_similarity * 0.8)
        else:
            return min(0.95, avg_similarity)
    
    def set_max_chunks(self, max_chunks: int):
        """Update maximum chunks to consider"""
        self.max_retrieved_chunks = max(1, min(10, max_chunks))
        logger.info(f"[MINI-LLM] Max chunks set to: {self.max_retrieved_chunks}")

# Global mini LLM service instance
mini_llm_service = MiniLLMService()
