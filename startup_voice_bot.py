#!/usr/bin/env python3
"""
Voice Bot Startup - Ensure Document Always Available
"""

import sys
import os
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

def startup_voice_bot():
    try:
        from app.core.session_store import store, DocumentRecord
        from app.services.rag_service import build_index
        
        print("🚀 Voice Bot Startup - Ensuring Document Available...")
        
        # Check if document exists
        doc_id = 'healthcare-plus-persistent'
        existing_doc = store.get_doc(doc_id)
        
        if existing_doc:
            print(f"✅ Document already exists: {existing_doc.filename}")
            return doc_id
        
        # Create document if not exists
        print("❌ Document not found - creating it...")
        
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
        
        record = DocumentRecord(
            doc_id=doc_id,
            filename='healthcare_plus.txt',
            text=content,
            word_count=len(content.split()),
            preview=content[:400]
        )
        
        store.save_doc(record)
        build_index(doc_id, content)
        
        print(f"✅ Document created: {doc_id}")
        return doc_id
        
    except Exception as e:
        print(f"❌ Startup failed: {e}")
        return None

if __name__ == "__main__":
    doc_id = startup_voice_bot()
    
    if doc_id:
        print(f"\n🎉 Voice Bot Ready!")
        print(f"📄 Use doc_id: {doc_id}")
        print(f"🚀 Start server: uvicorn main:app --reload --port 8000")
    else:
        print(f"\n❌ Voice Bot Startup Failed!")
        sys.exit(1)
