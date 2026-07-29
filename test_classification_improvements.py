#!/usr/bin/env python3
"""Test script for classification.py improvements."""

import sys
import os
sys.path.append(os.path.join(os.path.dirname(__file__), 'app'))

from app.pipeline.classification import classify_documents, extract_document_name, has_document_title, merge_continuation_pages
from app.pipeline.ocr import PAGE_SEPARATOR

def test_document_name_extraction():
    """Test document name extraction functionality."""
    print("Testing Document Name Extraction...")
    
    # Test case 1: Known title pattern
    text1 = "HOSPITAL INSURANCE CLAIM FORM\nPatient Name: John Doe\nPolicy No: 12345"
    name1 = extract_document_name(text1)
    print(f"Test 1 - Title pattern: '{name1}'")
    assert "HOSPITAL INSURANCE CLAIM FORM" in name1
    
    # Test case 2: ALL CAPS title
    text2 = "MEDICAL REPORT\nDoctor: Dr. Smith\nDate: 2024-01-15"
    name2 = extract_document_name(text2)
    print(f"Test 2 - ALL CAPS: '{name2}'")
    assert "MEDICAL REPORT" in name2
    
    # Test case 3: Centered text
    text3 = "           DISCHARGE SUMMARY           \nPatient discharged on..."
    name3 = extract_document_name(text3)
    print(f"Test 3 - Centered: '{name3}'")
    assert "DISCHARGE SUMMARY" in name3
    
    print("✓ Document name extraction tests passed!\n")


def test_document_title_detection():
    """Test document title detection functionality."""
    print("Testing Document Title Detection...")
    
    # Test case 1: Has title
    text_with_title = "HOSPITAL BILL\nItem 1: $100\nItem 2: $200"
    has_title1 = has_document_title(text_with_title)
    print(f"Test 1 - Has title: {has_title1}")
    assert has_title1
    
    # Test case 2: No title (continuation page)
    text_no_title = "Item 3: $150\nItem 4: $75\nTotal: $525"
    has_title2 = has_document_title(text_no_title)
    print(f"Test 2 - No title: {has_title2}")
    assert not has_title2
    
    print("✓ Document title detection tests passed!\n")


def test_multi_page_merging():
    """Test multi-page document merging functionality."""
    print("Testing Multi-Page Document Merging...")
    
    # Create test documents - claim form split across two pages
    page1_text = "HOSPITAL INSURANCE CLAIM FORM\nPatient Name: Jane Doe\nPolicy No: 67890"
    page2_text = "Diagnosis: Broken arm\nTreatment: Cast application\nTotal Cost: $1200"
    
    documents = [
        {
            "document_index": 0,
            "document_type": "claim_form",
            "document_name": "HOSPITAL INSURANCE CLAIM FORM",
            "text": page1_text
        },
        {
            "document_index": 1,
            "document_type": "unknown",
            "document_name": "Diagnosis: Broken arm",
            "text": page2_text
        }
    ]
    
    merged = merge_continuation_pages(documents)
    print(f"Original documents: {len(documents)}")
    print(f"Merged documents: {len(merged)}")
    print(f"Merged text length: {len(merged[0]['text'])}")
    
    assert len(merged) == 1  # Should merge into one document
    assert "HOSPITAL INSURANCE CLAIM FORM" in merged[0]['text']
    assert "Diagnosis: Broken arm" in merged[0]['text']
    assert merged[0]['document_type'] == "claim_form"
    
    print("✓ Multi-page merging tests passed!\n")


def test_full_classification_pipeline():
    """Test the complete classification pipeline with improvements."""
    print("Testing Full Classification Pipeline...")
    
    # Create a multi-page document scenario
    claim_page1 = "HOSPITAL INSURANCE CLAIM FORM\nPatient Name: Bob Smith\nPolicy No: ABC123"
    claim_page2 = "Diagnosis: Flu\nTreatment: Medication\nCost: $250"
    bill_page1 = "MEDICAL BILL\nHospital: General Hospital\nPatient: Bob Smith"
    
    full_text = PAGE_SEPARATOR.join([claim_page1, claim_page2, bill_page1])
    
    results = classify_documents(full_text)
    
    print(f"Total classified documents: {len(results)}")
    for i, doc in enumerate(results):
        print(f"Document {i+1}: {doc['document_type']} - '{doc['document_name']}'")
    
    # Should have 2 documents: merged claim form + bill
    assert len(results) == 2
    assert results[0]['document_type'] == "claim_form"
    assert "HOSPITAL INSURANCE CLAIM FORM" in results[0]['document_name']
    assert "Diagnosis: Flu" in results[0]['text']  # Merged continuation
    assert results[1]['document_type'] == "bill"
    assert "MEDICAL BILL" in results[1]['document_name']
    
    print("✓ Full pipeline tests passed!\n")


if __name__ == "__main__":
    print("Running Classification Improvements Tests...\n")
    
    try:
        test_document_name_extraction()
        test_document_title_detection()
        test_multi_page_merging()
        test_full_classification_pipeline()
        
        print("🎉 All tests passed! Classification improvements are working correctly.")
        
    except Exception as e:
        print(f"❌ Test failed: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)