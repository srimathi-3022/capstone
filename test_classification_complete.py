#!/usr/bin/env python3
"""Comprehensive test for classification improvements."""

import sys
import os
sys.path.append(os.path.join(os.path.dirname(__file__), 'app'))

from app.pipeline.classification import classify_documents
from app.pipeline.ocr import PAGE_SEPARATOR

def test_real_world_scenario():
    """Test a realistic multi-page document scenario."""
    print("=== Real-World Multi-Page Document Test ===")
    
    # Simulate a real insurance claim bundle with multiple pages and documents
    
    # Page 1: Claim form header
    claim_page1 = """HOSPITAL INSURANCE CLAIM FORM
Patient Name: Sarah Johnson
Policy No: INS-789456
Date of Birth: 1985-03-15
Address: 123 Main Street"""
    
    # Page 2: Claim form continuation (no title)
    claim_page2 = """Diagnosis: Acute appendicitis
Treatment: Laparoscopic appendectomy
Date of Service: 2024-01-20
Treating Physician: Dr. Robert Smith
Total Amount: $8,450.00"""
    
    # Page 3: Medical bill
    bill_page1 = """MEDICAL BILL
General Hospital
123 Hospital Drive
Invoice #: INV-2024-001234

Patient: Sarah Johnson
Policy: INS-789456"""
    
    # Page 4: Bill continuation
    bill_page2 = """ITEMIZED CHARGES:
Surgery Fee: $5,500.00
Anesthesia: $1,200.00
Hospital Room: $1,500.00
Medications: $250.00
TOTAL: $8,450.00"""
    
    # Page 5: Discharge summary
    discharge = """DISCHARGE SUMMARY
Patient: Sarah Johnson
Admission Date: 2024-01-20
Discharge Date: 2024-01-22
Diagnosis: Acute appendicitis, resolved
Treatment: Successful laparoscopic appendectomy
Follow-up: Schedule appointment in 2 weeks"""
    
    # Combine all pages with separators
    full_document = PAGE_SEPARATOR.join([
        claim_page1, claim_page2, bill_page1, bill_page2, discharge
    ])
    
    # Process the document
    results = classify_documents(full_document)
    
    print(f"Original pages: 5")
    print(f"Classified documents: {len(results)}")
    print()
    
    for i, doc in enumerate(results):
        print(f"Document {i+1}:")
        print(f"  Type: {doc['document_type']}")
        print(f"  Name: {doc['document_name']}")
        print(f"  Text length: {len(doc['text'])} chars")
        print(f"  Contains: {doc['text'][:100]}...")
        print()
    
    # Verify expectations
    expected_docs = 3  # claim_form (merged), bill (merged), discharge_summary
    assert len(results) == expected_docs, f"Expected {expected_docs} documents, got {len(results)}"
    
    # Check claim form (should be merged)
    claim_doc = next((doc for doc in results if doc['document_type'] == 'claim_form'), None)
    assert claim_doc is not None, "Claim form not found"
    assert "HOSPITAL INSURANCE CLAIM FORM" in claim_doc['document_name']
    assert "Sarah Johnson" in claim_doc['text']
    assert "Acute appendicitis" in claim_doc['text']  # From page 2
    
    # Check bill (should be merged)
    bill_doc = next((doc for doc in results if doc['document_type'] == 'bill'), None)
    assert bill_doc is not None, "Bill not found"
    assert "MEDICAL BILL" in bill_doc['document_name']
    assert "General Hospital" in bill_doc['text']
    assert "ITEMIZED CHARGES" in bill_doc['text']  # From page 2
    
    # Check discharge summary
    discharge_doc = next((doc for doc in results if doc['document_type'] == 'discharge_summary'), None)
    assert discharge_doc is not None, "Discharge summary not found"
    assert "DISCHARGE SUMMARY" in discharge_doc['document_name']
    
    print("✓ All assertions passed!")
    print("✓ Multi-page documents were correctly merged!")
    print("✓ Document names were properly extracted!")
    print("✓ Document types were correctly classified!")


def test_edge_cases():
    """Test various edge cases."""
    print("\n=== Edge Case Tests ===")
    
    # Test 1: Single page document
    single_doc = "PRESCRIPTION\nPatient: John Doe\nMedication: Amoxicillin 500mg"
    results = classify_documents(single_doc)
    assert len(results) == 1
    assert results[0]['document_type'] == 'prescription'
    assert results[0]['document_name'] == 'PRESCRIPTION'
    print("✓ Single page document test passed")
    
    # Test 2: Empty continuation pages
    empty_test = PAGE_SEPARATOR.join([
        "MEDICAL REPORT\nPatient: Jane Doe",
        "",  # Empty page
        "Lab Results: Normal"
    ])
    results = classify_documents(empty_test)
    assert len(results) == 1  # Should merge into one document
    assert "Lab Results: Normal" in results[0]['text']
    print("✓ Empty continuation page test passed")
    
    # Test 3: No recognizable titles - each should remain separate 
    unknown_test = PAGE_SEPARATOR.join([
        "Some random text here",
        "More random content",
        "No clear document type"
    ])
    results = classify_documents(unknown_test)
    assert len(results) == 3  # Should remain as 3 separate unknown documents
    for doc in results:
        assert doc['document_type'] == 'unknown'
    print("✓ Unknown document handling test passed")


if __name__ == "__main__":
    print("Running Comprehensive Classification Tests...\n")
    
    try:
        test_real_world_scenario()
        test_edge_cases()
        
        print("\n🎉 ALL COMPREHENSIVE TESTS PASSED!")
        print("The classification improvements are working perfectly!")
        
    except Exception as e:
        print(f"❌ Test failed: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)