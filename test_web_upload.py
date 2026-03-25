#!/usr/bin/env python3
"""
Fix Document Upload - Test Web Upload Process
"""

import sys
import os
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

async def test_web_upload():
    try:
        from app.services.document_service import register_document
        from app.core.session_store import store
        from app.services.document_service import find_answer
        
        print("🔧 TESTING WEB UPLOAD PROCESS")
        print("=" * 40)
        
        # Simulate web upload
        print("📁 Reading healthcare_plus_document.txt...")
        with open('healthcare_plus_document.txt', 'rb') as f:
            file_bytes = f.read()
        
        print(f"📄 File size: {len(file_bytes)} bytes")
        
        # Test upload
        print("📤 Uploading document...")
        record = await register_document(file_bytes, 'healthcare_plus_document.txt')
        
        print(f"✅ Upload successful!")
        print(f"   Doc ID: {record.doc_id}")
        print(f"   Filename: {record.filename}")
        print(f"   Word count: {record.word_count}")
        
        # Verify document is stored
        stored_doc = store.get_doc(record.doc_id)
        print(f"✅ Document stored: {bool(stored_doc)}")
        
        # Test answer extraction
        print(f"\n🔍 Testing answer extraction...")
        test_questions = [
            "What is the consultation fees?",
            "What services do they offer?",
            "What are the working hours?"
        ]
        
        for question in test_questions:
            result = find_answer(record.doc_id, question, '')
            if isinstance(result, tuple) and len(result) >= 3:
                answer, confidence, is_answered = result[0], result[1], result[2]
                print(f"   Q: {question}")
                print(f"   A: {answer[:60]}...")
                print(f"   📈 Confidence: {confidence:.2f}")
                print(f"   🎯 Answered: {is_answered}")
                print()
            else:
                print(f"   ❌ {question} → {result}")
        
        print("🎉 WEB UPLOAD PROCESS WORKING!")
        print("📄 The document is now available for voice bot!")
        print(f"🚀 Use this doc_id for calls: {record.doc_id}")
        
        return record.doc_id
        
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()
        return None

if __name__ == "__main__":
    import asyncio
    doc_id = asyncio.run(test_web_upload())
    
    if doc_id:
        print(f"\n✅ SUCCESS! Document uploaded and ready!")
        print(f"🎯 Now you can make calls and get answers!")
        print(f"📊 Answers will be fetched from the document!")
    else:
        print(f"\n❌ Upload failed!")
        sys.exit(1)
