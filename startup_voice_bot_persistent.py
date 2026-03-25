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
        
        print("🚀 VOICE BOT STARTUP - ENSURING DOCUMENT AVAILABLE")
        print("=" * 55)
        
        # Check if persistent document exists
        doc_id = 'healthcare-plus-persistent'
        existing_doc = store.get_doc(doc_id)
        
        if existing_doc:
            print(f"✅ Persistent document already exists: {existing_doc.filename}")
            print(f"📊 Word count: {existing_doc.word_count}")
            print(f"📄 Text preview: {existing_doc.text[:50]}...")
            return doc_id
        
        # Create document if not exists
        print("❌ Persistent document not found - creating it...")
        
        content = '''Healthcare Plus - Complete Medical Services

Healthcare Plus is a comprehensive medical facility providing quality healthcare services to patients with experienced doctors and modern medical equipment.

Consultation Fees:
- General consultation: $50 per visit
- Specialist consultation: $100 per visit  
- Emergency visit: $150 per visit
- Laboratory tests: starting from $25
- X-ray services: $50 and above
- Ultrasound: $75 and above
- CT scans: $150 and above

Available Services:
- General medicine consultations
- Specialist appointments (cardiology, neurology, orthopedics)
- Emergency medical care 24/7
- Laboratory diagnostic services
- Radiology and imaging services
- Pharmacy services
- Preventive health checkups
- Vaccination services
- Women's health services
- Pediatric care

Working Hours:
Monday to Friday: 8:00 AM to 8:00 PM
Saturday: 9:00 AM to 6:00 PM  
Sunday: 10:00 AM to 4:00 PM
Emergency Services: Available 24 hours, 7 days a week

Contact Information:
Main Phone: (555) 123-4567
Emergency Hotline: (555) 123-4568
Email: info@healthcareplus.com
Address: 123 Medical Street, Health City, HC 12345
Website: www.healthcareplus.com

Insurance and Payment:
- Medicare and Medicaid accepted
- Most private insurance plans accepted
- Self-pay patients welcome
- Payment plans available
- Credit card payments accepted

Special Programs:
- Senior citizen wellness program
- Diabetes management program
- Heart health screening
- Women's health initiative
- Children's health camp

Healthcare Plus is committed to providing excellent medical care with experienced doctors and modern equipment.'''
        
        record = DocumentRecord(
            doc_id=doc_id,
            filename='healthcare_plus.txt',
            text=content,
            word_count=len(content.split()),
            preview=content[:400]
        )
        
        store.save_doc(record)
        build_index(doc_id, content)
        
        print(f"✅ Persistent document created: {doc_id}")
        print(f"📝 Filename: {record.filename}")
        print(f"📊 Word count: {record.word_count}")
        return doc_id
        
    except Exception as e:
        print(f"❌ Startup failed: {e}")
        return None

if __name__ == "__main__":
    doc_id = startup_voice_bot()
    
    if doc_id:
        print(f"\n🎉 VOICE BOT READY!")
        print(f"📄 Use doc_id: {doc_id}")
        print(f"🚀 Start server: uvicorn main:app --reload --port 8000")
        print(f"📞 Voice bot will respond to document questions!")
    else:
        print(f"\n❌ Voice bot startup failed!")
        sys.exit(1)
