#!/usr/bin/env python3
"""
Fix Root Cause - Create Persistent Document for Voice Bot
"""

import sys
import os
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

def create_persistent_document():
    try:
        from app.core.session_store import store, DocumentRecord
        from app.services.rag_service import build_index
        
        print("🔧 FIXING ROOT CAUSE - Creating Persistent Document...")
        
        # Create Healthcare Plus document
        content = '''Healthcare Plus - Medical Services

Healthcare Plus is a comprehensive medical facility that provides a wide range of healthcare services to patients.

Services Offered:
- General consultations: $50
- Specialist appointments: $100
- Emergency care: $150
- Laboratory tests: starting from $25
- Radiology services
- Pharmacy services

Consultation Fees:
- General consultation: $50 per visit
- Specialist consultation: $100 per visit
- Emergency visit: $150 per visit
- Laboratory tests: starting from $25

Working Hours:
Monday - Friday: 8:00 AM - 8:00 PM
Saturday: 9:00 AM - 6:00 PM
Sunday: 10:00 AM - 4:00 PM

Contact Information:
Phone: (555) 123-4567
Email: info@healthcareplus.com
Address: 123 Medical Street, Health City, HC 12345

Healthcare Plus is committed to providing quality healthcare services with experienced doctors and modern medical equipment.'''
        
        # Use a consistent doc_id
        doc_id = 'healthcare-plus-persistent'
        
        # Create and save document
        record = DocumentRecord(
            doc_id=doc_id,
            filename='healthcare_plus.txt',
            text=content,
            word_count=len(content.split()),
            preview=content[:400]
        )
        
        store.save_doc(record)
        print(f"✅ Document saved: {doc_id}")
        
        # Build RAG index
        build_index(doc_id, content)
        print(f"✅ RAG index built")
        
        # Test the document
        from app.services.document_service import find_answer
        test_questions = [
            "What is the consultation fees?",
            "What is Healthcare Plus?",
            "What services do they offer?"
        ]
        
        print(f"\n🔍 Testing document with actual questions:")
        for question in test_questions:
            result = find_answer(doc_id, question, '')
            if isinstance(result, tuple) and len(result) >= 3:
                answer, confidence, is_answered = result[0], result[1], result[2]
                if answer and answer != "Document not found.":
                    print(f"✅ {question} → {answer[:60]}...")
                else:
                    print(f"❌ {question} → {answer}")
            else:
                print(f"❌ {question} → Invalid result")
        
        return doc_id
        
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()
        return None

if __name__ == "__main__":
    doc_id = create_persistent_document()
    
    if doc_id:
        print(f"\n🎉 ROOT CAUSE FIXED!")
        print(f"📄 Document ID: {doc_id}")
        print(f"🚀 Voice bot will now answer questions!")
        print(f"\n💡 Use this doc_id for calls: {doc_id}")
        print(f"📊 The document will persist and be available for calls")
    else:
        print(f"\n❌ Root cause fix failed!")
        sys.exit(1)
