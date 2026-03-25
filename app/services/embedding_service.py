"""
app/services/embedding_service.py
Advanced embedding similarity + mini LLM answer generation
"""

import logging
import json
import os
import numpy as np
from pathlib import Path
from typing import List, Tuple, Optional
import torch
from sentence_transformers import SentenceTransformer
import faiss

from app.core.config import settings
from app.services.rag_service import get_index, Chunk
from app.core.performance import performance_tracker, track_performance

# Set Hugging Face cache directories before importing models
os.environ['HF_HOME'] = settings.HF_HOME
os.environ['TRANSFORMERS_CACHE'] = settings.TRANSFORMERS_CACHE
os.environ['SENTENCE_TRANSFORMERS_HOME'] = settings.SENTENCE_TRANSFORMERS_HOME

logger = logging.getLogger(__name__)

class EmbeddingService:
    def __init__(self):
        # Use lighter model for faster downloads and better performance
        self.model_name = settings.EMBEDDING_MODEL
        self.model = None
        self.index_cache = {}
        self.text_cache = {}
        
        # Ensure cache directories exist
        Path(settings.HF_HOME).mkdir(parents=True, exist_ok=True)
        Path(settings.TRANSFORMERS_CACHE).mkdir(parents=True, exist_ok=True)
        Path(settings.SENTENCE_TRANSFORMERS_HOME).mkdir(parents=True, exist_ok=True)
        
        logger.info(f"[EMBEDDING] Model: {self.model_name}")
        logger.info(f"[EMBEDDING] Cache: {settings.HF_HOME}")
    
    def load_model(self):
        """Lazy load the embedding model"""
        if self.model is None:
            logger.info(f"[EMBEDDING] Loading model: {self.model_name}")
            logger.info(f"[EMBEDDING] Cache directory: {settings.SENTENCE_TRANSFORMERS_HOME}")
            
            self.model = SentenceTransformer(
                self.model_name,
                cache_folder=settings.SENTENCE_TRANSFORMERS_HOME
            )
            logger.info("[EMBEDDING] Model loaded successfully")
    
    def create_embeddings(self, texts: List[str]) -> np.ndarray:
        """Create embeddings for a list of texts"""
        self.load_model()
        
        logger.info(f"[EMBEDDING] Creating embeddings for {len(texts)} texts")
        embeddings = self.model.encode(
            texts, 
            batch_size=32,
            show_progress_bar=False,
            convert_to_numpy=True
        )
        
        return embeddings.astype('float32')
    
    def build_index(self, doc_id: str):
        """Build FAISS index for document chunks"""
        if doc_id in self.index_cache:
            return self.index_cache[doc_id]
        
        index = get_index(doc_id)
        if not index or not index.chunks:
            logger.warning(f"[EMBEDDING] No chunks found for doc_id: {doc_id}")
            return None
        
        # Extract text from chunks
        chunk_texts = []
        chunk_metadata = []
        
        for i, chunk in enumerate(index.chunks):
            chunk_texts.append(chunk.text)
            chunk_metadata.append({
                'id': i,
                'text': chunk.text,
                'heading': chunk.heading,
                'tokens': len(chunk.tokens)
            })
        
        # Create embeddings
        embeddings = self.create_embeddings(chunk_texts)
        
        # Build FAISS index
        dimension = embeddings.shape[1]
        faiss_index = faiss.IndexFlatL2(dimension)
        faiss_index.add(embeddings)
        
        # Cache the index and metadata
        self.index_cache[doc_id] = {
            'faiss_index': faiss_index,
            'metadata': chunk_metadata,
            'model_name': self.model_name
        }
        
        logger.info(f"[EMBEDDING] Built index for {doc_id}: {len(chunk_texts)} chunks, {dimension}D")
        return self.index_cache[doc_id]
    
    @track_performance("embedding_search")
    def search_similar(self, doc_id: str, query: str, top_k: int = 8) -> List[dict]:
        """Search for similar chunks using embedding similarity - enhanced"""
        index_data = self.build_index(doc_id)
        if not index_data:
            return []
        
        # Create query embedding
        query_embedding = self.create_embeddings([query])
        
        # Search FAISS index for more results
        distances, indices = index_data['faiss_index'].search(query_embedding, top_k)
        
        # Return results with metadata and better filtering
        results = []
        for i, (dist, idx) in enumerate(zip(distances[0], indices[0])):
            if idx < len(index_data['metadata']):
                metadata = index_data['metadata'][idx].copy()
                similarity = float(1 / (1 + dist))  # Convert distance to similarity
                
                # Include more chunks with lower threshold
                if similarity > 0.05:  # Very low threshold to get more results
                    metadata['similarity_score'] = similarity
                    metadata['rank'] = i + 1
                    results.append(metadata)
        
        logger.info(f"[EMBEDDING] Found {len(results)} similar chunks for query: {query}")
        return results
    
    def clear_cache(self, doc_id: str = None):
        """Clear embedding cache for specific document or all"""
        if doc_id:
            self.index_cache.pop(doc_id, None)
            logger.info(f"[EMBEDDING] Cleared cache for {doc_id}")
        else:
            self.index_cache.clear()
            logger.info("[EMBEDDING] Cleared all cache")

# Global embedding service instance
embedding_service = EmbeddingService()
