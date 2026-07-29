#!/usr/bin/env python3
"""
Test script for document title detection regression fix.
Tests the consistency between has_document_title() and classify_single_document().
"""

from app.pipeline.classification import has_document_title, classify_single_document, classify_documents
from app.pipeline.ocr import PAGE_SEPARATOR

def test_consistency():
    """Test that has_document_title() and classify_single_document() are consistent."""
    
    # Test documents of each type
    test_documents = [
        # Claim form
        """HOSPITAL INSURANCE CLAIM FORM
        
        Patient Name: John Doe
        Policy Number: POL12345
        Claim ID: CLM67890
        
        This is a claim form content...""",
        
        # Bill
        """MEDICAL BILL
        
        Patient: Jane Smith
        Date: 2024-01-15
        
        Itemized Charges:
        Consultation: $150
        Lab Tests: $200
        Total Bill: $350""",
        
        # Discharge Summary
        """DISCHARGE SUMMARY
        
        Patient: Bob Johnson
        Discharge Date: 2024-01-20
        Diagnosis: Recovery successful
        
        Patient discharged in good condition...""",
        
        # Prescription
        """PRESCRIPTION
        
        Patient: Alice Brown  
        Medication: Amoxicillin 500mg
        Take 3 tablets daily
        
        Dosage instructions...""",
        
        # Medical Report
        """MEDICAL REPORT
        
        Patient: Charlie Wilson
        Lab Results: Normal
        Test Results: Within range
        
        All tests completed successfully...""",
        
        # Unknown document (continuation page)
        """This is just continuation text
        without any recognizable title.
        
        It should be treated as unknown
        and merged with previous document."""
    ]
    
    print("Testing consistency between has_document_title() and classify_single_document()...")
    print("=" * 80)
    
    all_consistent = True
    
    for i, doc_text in enumerate(test_documents):
        doc_type = classify_single_document(doc_text)
        has_title = has_document_title(doc_text)
        expected_has_title = doc_type != "unknown"
        
        status = "✓ PASS" if has_title == expected_has_title else "✗ FAIL"
        consistency = "CONSISTENT" if has_title == expected_has_title else "INCONSISTENT"
        
        print(f"Document {i+1}:")
        print(f"  Type: {doc_type}")
        print(f"  Has title: {has_title}")
        print(f"  Expected has title: {expected_has_title}")
        print(f"  Result: {status} - {consistency}")
        print()
        
        if has_title != expected_has_title:
            all_consistent = False
    
    return all_consistent


def test_multi_document_classification():
    """Test multi-document PDF classification with different document types."""
    
    # Create a multi-document PDF text with different document types
    claim_form = """HOSPITAL INSURANCE CLAIM FORM

Patient Name: John Doe  
Policy Number: POL12345
Claim ID: CLM67890

This is the first page of claim form."""

    claim_form_page2 = """Additional patient information:
- Previous medical history
- Treatment details  
- Recovery progress
- Follow-up instructions

This page contains additional details and information."""

    bill = """MEDICAL BILL

Patient: John Doe
Date: 2024-01-15
Bill ID: BILL789

Itemized Charges:
Consultation: $150
Lab Tests: $200
Total Bill: $350"""

    discharge = """DISCHARGE SUMMARY

Patient: John Doe
Discharge Date: 2024-01-20  
Diagnosis: Recovery successful

Patient discharged in good condition.
Follow-up required in 2 weeks."""

    # Combine documents with page separator
    multi_doc_text = PAGE_SEPARATOR.join([claim_form, claim_form_page2, bill, discharge])
    
    print("Testing multi-document classification...")
    print("=" * 80)
    
    # Classify the multi-document text
    results = classify_documents(multi_doc_text)
    
    print(f"Number of classified documents: {len(results)}")
    print()
    
    expected_types = ["claim_form", "bill", "discharge_summary"]
    expected_count = 3  # claim form + continuation should merge into 1, plus bill, plus discharge = 3 total
    
    success = len(results) == expected_count
    
    for i, doc in enumerate(results):
        print(f"Document {i+1}:")
        print(f"  Type: {doc['document_type']}")
        print(f"  Name: {doc['document_name']}")
        print(f"  Text preview: {doc['text'][:100]}...")
        print()
    
    if success:
        print("✓ SUCCESS: Correct number of documents detected")
        print("✓ No legitimate documents disappeared due to incorrect merging")
    else:
        print(f"✗ FAILURE: Expected {expected_count} documents, got {len(results)}")
        print("✗ Some legitimate documents may have been incorrectly merged")
    
    return success


def test_edge_cases():
    """Test edge cases for the fix."""
    
    print("Testing edge cases...")
    print("=" * 80)
    
    # Test case 1: Document with similar but not exact patterns
    test1 = """MEDICAL INSURANCE FORM
    
    This has similar words but different pattern.
    Should be classified based on content."""
    
    # Test case 2: Empty/minimal document  
    test2 = "Just a few words"
    
    # Test case 3: Document with multiple potential titles
    test3 = """LAB RESULTS
    
    Patient: Test Patient
    DISCHARGE SUMMARY mentioned in text
    
    But this is actually lab results."""
    
    test_cases = [
        ("Similar pattern test", test1),
        ("Minimal document test", test2), 
        ("Multiple title mentions test", test3)
    ]
    
    all_passed = True
    
    for name, doc_text in test_cases:
        doc_type = classify_single_document(doc_text)
        has_title = has_document_title(doc_text)
        expected_has_title = doc_type != "unknown"
        
        status = "✓ PASS" if has_title == expected_has_title else "✗ FAIL"
        
        print(f"{name}:")
        print(f"  Type: {doc_type}")
        print(f"  Has title: {has_title}")
        print(f"  Expected: {expected_has_title}")
        print(f"  Result: {status}")
        print()
        
        if has_title != expected_has_title:
            all_passed = False
    
    return all_passed


def main():
    """Run all tests for the classification regression fix."""
    
    print("DOCUMENT TITLE DETECTION REGRESSION FIX - TEST SUITE")
    print("=" * 80)
    print()
    
    # Run all test suites
    test1_passed = test_consistency()
    print("\n" + "=" * 80 + "\n")
    
    test2_passed = test_multi_document_classification() 
    print("\n" + "=" * 80 + "\n")
    
    test3_passed = test_edge_cases()
    print("\n" + "=" * 80 + "\n")
    
    # Summary
    all_tests_passed = test1_passed and test2_passed and test3_passed
    
    print("TEST SUMMARY:")
    print(f"Consistency test: {'✓ PASS' if test1_passed else '✗ FAIL'}")
    print(f"Multi-document test: {'✓ PASS' if test2_passed else '✗ FAIL'}")
    print(f"Edge cases test: {'✓ PASS' if test3_passed else '✗ FAIL'}")
    print()
    
    if all_tests_passed:
        print("🎉 ALL TESTS PASSED - Regression fix successful!")
        print("✓ has_document_title() and classify_single_document() are now consistent")
        print("✓ No legitimate documents disappear from classification")
        print("✓ Multi-page documents still merge correctly")
    else:
        print("❌ SOME TESTS FAILED - Please review the implementation")
    
    return 0 if all_tests_passed else 1


if __name__ == "__main__":
    import sys
    sys.exit(main())