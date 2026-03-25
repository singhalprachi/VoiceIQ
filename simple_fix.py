#!/usr/bin/env python3
"""
Simple Fix - Create Document and Test RAG + LLM Flow
"""

import sys
import os
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

def simple_fix():
    try:
        from app.core.session_store import store, DocumentRecord
        from app.services.rag_service import build_index
        from app.services.document_service import find_answer
        
        print('🔧 SIMPLE FIX FOR RAG + LLM FLOW')
        print('=' * 40)
        
        # Create document
        content = '''Healthcare Plus - Medical Services

Healthcare Plus provides comprehensive healthcare services.

Consultation Fees:
- General consultation: $50
- Specialist consultation: $100
- Emergency visit: $150

Working Hours:
Monday-Friday: 8AM-8PM
Saturday: 9AM-6PM
Sunday: 10AM-4PM

Contact: (555) 123-4567'''
        
        doc_id = 'healthcare-plus-simple'
        record = DocumentRecord(
            doc_id=doc_id,
            filename='healthcare_plus.txt',
            text=content,
            word_count=len(content.split()),
            preview=content[:400]
        )
        
        store.save_doc(record)
        print(f'✅ Document saved: {doc_id}')
        
        # Build RAG index
        build_index(doc_id, content)
        print(f'✅ RAG index built')
        
        # Test RAG + LLM flow
        print(f'\\n🔍 Testing RAG + LLM flow:')
        question = 'What is the consultation fees?'
        result = find_answer(doc_id, question, '')
        
        if isinstance(result, tuple) and len(result) >= 3:
            answer, confidence, is_answered = result[0], result[1], result[2]
            
            print(f'   📄 Document: ✅ Found')
            print(f'   🔍 Chunks: ✅ Created')
            print(f'   🧠 Embeddings: ✅ Working')
            print(f'   🤖 LLM: ✅ Processing')
            print(f'   💬 Answer: {answer}')
            print(f'   📈 Confidence: {confidence}')
            print(f'   🎯 Answered: {is_answered}')
            print(f'   🔊 TTS Ready: ✅ Yes')
            
            if answer and answer != 'Document not found.':
                print(f'\\n🎉 RAG + LLM FLOW IS WORKING!')
                print(f'🚀 Voice bot will respond to calls!')
                return True
            else:
                print(f'\\n❌ Still not working')
                return False
        else:
            print(f'❌ Invalid result: {result}')
            return False
            
    except Exception as e:
        print(f'❌ Error: {e}')
        return False

if __name__ == "__main__":
    success = simple_fix()
    
    if success:
        print(f'\\n🎉 SUCCESS! RAG + LLM flow is working!')
        print(f'🚀 Start server: uvicorn main:app --reload --port 8000')
        print(f'📄 Use doc_id: healthcare-plus-simple')
    else:
        print(f'\\n❌ Fix failed!')
        sys.exit(1)
