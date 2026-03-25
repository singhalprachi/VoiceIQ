#!/usr/bin/env python3
"""
Debug Document Upload Process
"""

import sys
import os
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

async def debug_document_upload():
    try:
        from app.services.document_service import extract_text, register_document
        from app.core.session_store import DocumentRecord, store
        from app.services.rag_service import build_index
        
        # Create a test file content
        content = '''Healthcare Plus - Medical Services

Healthcare Plus is a comprehensive medical facility that provides a wide range of healthcare services to patients.

Services Offered:
- General consultations
- Specialist appointments
- Emergency care
- Laboratory tests
- Radiology services
- Pharmacy services

Consultation Fees:
- General consultation: $50
- Specialist consultation: $100
- Emergency visit: $150
- Laboratory tests: starting from $25

Working Hours:
Monday - Friday: 8:00 AM - 8:00 PM
Saturday: 9:00 AM - 6:00 PM
Sunday: 10:00 AM - 4:00 PM

Contact Information:
Phone: (555) 123-4567
Email: info@healthcareplus.com
Address: 123 Medical Street, Health City, HC 12345

Healthcare Plus is committed to providing quality healthcare services to all patients with experienced doctors and modern medical equipment.'''
        
        print("🔍 Testing document upload process...")
        
        # Test 1: Direct register_document
        print("\n1. Testing register_document function...")
        try:
            record = await register_document(content.encode('utf-8'), 'healthcare_plus.txt')
            print(f"✅ register_document successful: {record.doc_id}")
            print(f"   Filename: {record.filename}")
            print(f"   Word count: {record.word_count}")
            print(f"   Text preview: {record.text[:100]}...")
        except Exception as e:
            print(f"❌ register_document failed: {e}")
            import traceback
            traceback.print_exc()
            return False
        
        # Test 2: Check store
        print("\n2. Checking document store...")
        docs = store.list_docs()
        print(f"Documents in store: {len(docs)}")
        for doc in docs:
            print(f"  - {doc.doc_id}: {doc.filename}")
        
        # Test 3: Test find_answer
        print("\n3. Testing find_answer...")
        try:
            from app.services.document_service import find_answer
            result = find_answer(record.doc_id, 'What is Healthcare Plus?', '')
            print(f"✅ find_answer result: {result[:2]}")
        except Exception as e:
            print(f"❌ find_answer failed: {e}")
        
        return True
        
    except Exception as e:
        print(f"❌ Debug failed: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    import asyncio
    print("🔧 Debugging document upload process...")
    success = asyncio.run(debug_document_upload())
    
    if success:
        print("\n🎉 Debug completed successfully!")
    else:
        print("\n❌ Debug failed!")
        sys.exit(1)
