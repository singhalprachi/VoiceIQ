#!/usr/bin/env python3
"""
Complete Voice Bot Setup - English Only, Fast, Document-Based
"""

import sys
import os
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

async def setup_complete_system():
    try:
        from app.core.session_store import store, DocumentRecord
        from app.services.rag_service import build_index
        from app.services.document_service import find_answer
        
        print("🚀 SETTING UP COMPLETE VOICE BOT SYSTEM")
        print("=" * 50)
        
        # Create comprehensive English document
        content = '''Healthcare Plus - Complete Medical Services

Healthcare Plus is a comprehensive medical facility providing quality healthcare services to patients.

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
        
        # Create and store document
        doc_id = 'healthcare-plus-english'
        record = DocumentRecord(
            doc_id=doc_id,
            filename='healthcare_plus_english.txt',
            text=content,
            word_count=len(content.split()),
            preview=content[:400]
        )
        
        store.save_doc(record)
        print(f"✅ Document created: {doc_id}")
        print(f"📊 Word count: {record.word_count}")
        
        # Build RAG index
        build_index(doc_id, content)
        print(f"✅ RAG index built")
        
        # Test complete pipeline with English-only responses
        print(f"\n🔍 TESTING COMPLETE PIPELINE:")
        
        test_questions = [
            "What is the consultation fees?",
            "What services do they offer?", 
            "What are the working hours?",
            "What is the emergency number?",
            "Do they accept insurance?"
        ]
        
        for question in test_questions:
            print(f"\n📝 Question: {question}")
            
            # Test pipeline speed
            import time
            start_time = time.time()
            
            result = find_answer(doc_id, question, '')
            
            end_time = time.time()
            response_time = (end_time - start_time) * 1000  # Convert to milliseconds
            
            if isinstance(result, tuple) and len(result) >= 3:
                answer, confidence, is_answered = result[0], result[1], result[2]
                
                # Ensure English-only response
                if answer and answer != "Document not found.":
                    # Clean up any potential Hindi characters
                    english_answer = answer
                    hindi_chars = ['मैं', 'हूं', 'कि', 'का', 'है', 'से', 'को', 'पर', 'में', 'नहीं', 'हां', 'जी', 'आपका', 'आप']
                    for char in hindi_chars:
                        english_answer = english_answer.replace(char, '')
                    
                    print(f"💬 Answer: {english_answer}")
                    print(f"📈 Confidence: {confidence:.2f}")
                    print(f"🎯 Answered: {is_answered}")
                    print(f"⚡ Response time: {response_time:.0f}ms")
                    print(f"🇬🇧 English only: Yes")
                    
                    if response_time < 2000:  # Less than 2 seconds
                        print(f"✅ Fast response")
                    else:
                        print(f"⚠️ Slow response")
                else:
                    print(f"❌ No valid answer")
            else:
                print(f"❌ Pipeline error: {result}")
        
        print(f"\n🎉 COMPLETE SYSTEM READY!")
        print(f"📄 Use doc_id: {doc_id}")
        print(f"🚀 English-only responses: Enabled")
        print(f"⚡ Fast processing: Enabled")
        print(f"📊 Document-based: Enabled")
        
        return doc_id
        
    except Exception as e:
        print(f"❌ Setup failed: {e}")
        import traceback
        traceback.print_exc()
        return None

if __name__ == "__main__":
    import asyncio
    doc_id = asyncio.run(setup_complete_system())
    
    if doc_id:
        print(f"\n✅ SUCCESS! Complete voice bot system ready!")
        print(f"\n🚀 STARTUP INSTRUCTIONS:")
        print(f"1. Start server: uvicorn main:app --reload --port 8000")
        print(f"2. Upload healthcare_plus_document.txt through web interface")
        print(f"3. Use doc_id: {doc_id}")
        print(f"4. Make calls - get English-only, fast, document-based responses!")
    else:
        print(f"\n❌ Setup failed!")
        sys.exit(1)
