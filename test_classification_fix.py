#!/usr/bin/env python3
"""
Test script to verify the classification fix for CLAIM ACKNOWLEDGMENT SHEET documents.
"""

from app.pipeline.classification import classify_single_document

def test_claim_acknowledgment_classification():
    """Test that CLAIM ACKNOWLEDGMENT SHEET documents are classified as claim_form."""
    
    # Test cases for the new patterns
    test_cases = [
        # Original patterns (should still work)
        {
            "text": "CLAIM FORM\nPatient Name: John Doe\nPolicy No: 12345",
            "expected": "claim_form",
            "description": "Original CLAIM FORM pattern"
        },
        {
            "text": "INSURANCE CLAIM\nPatient Name: Jane Smith\nClaim ID: ABC123",
            "expected": "claim_form",
            "description": "Original INSURANCE CLAIM pattern"
        },
        {
            "text": "CLAIM ID: XYZ789\nPatient Name: Bob Johnson",
            "expected": "claim_form",
            "description": "Original CLAIM ID pattern"
        },
        
        # New patterns (the fix)
        {
            "text": "CLAIM ACKNOWLEDGMENT SHEET\nPatient Name: Alice Brown\nPolicy Number: 98765",
            "expected": "claim_form",
            "description": "CLAIM ACKNOWLEDGMENT SHEET pattern (main fix)"
        },
        {
            "text": "ACKNOWLEDGMENT SHEET\nFor Insurance Claim Processing\nPatient: Charlie Wilson",
            "expected": "claim_form",
            "description": "ACKNOWLEDGMENT SHEET pattern"
        },
        {
            "text": "TPA CLAIM PROCESSING\nThird Party Administrator\nPatient Name: David Lee",
            "expected": "claim_form",
            "description": "TPA pattern"
        },
        {
            "text": "THIRD PARTY ADMINISTRATOR\nClaim Processing Form\nPatient: Emma Davis",
            "expected": "claim_form",
            "description": "THIRD PARTY ADMINISTRATOR pattern"
        },
        {
            "text": "HEALTH SERVICES CLAIM\nPatient Name: Frank Miller\nPolicy: HSC001",
            "expected": "claim_form",
            "description": "HEALTH SERVICES pattern"
        },
        {
            "text": "Insurance Policy Information\nPOLICY NO: POL123456\nPatient: Grace Taylor",
            "expected": "claim_form",
            "description": "POLICY NO pattern"
        },
        {
            "text": "Medical Claim Form\nPOLICY NUMBER: POL789012\nPatient: Henry Anderson",
            "expected": "claim_form",
            "description": "POLICY NUMBER pattern"
        },
        
        # Non-claim documents (should not be affected)
        {
            "text": "MEDICAL REPORT\nPatient: John Doe\nTest Results: Normal",
            "expected": "medical_report",
            "description": "Medical report (should remain unchanged)"
        },
        {
            "text": "DISCHARGE SUMMARY\nPatient discharged on 2024-01-01\nDiagnosis: Recovery complete",
            "expected": "discharge_summary",
            "description": "Discharge summary (should remain unchanged)"
        },
        {
            "text": "Some random document text without any specific patterns",
            "expected": "unknown",
            "description": "Unknown document (should remain unknown)"
        }
    ]
    
    print("Testing claim form classification patterns...\n")
    
    all_passed = True
    
    for i, test_case in enumerate(test_cases, 1):
        result = classify_single_document(test_case["text"])
        passed = result == test_case["expected"]
        
        status = "✓ PASS" if passed else "✗ FAIL"
        print(f"Test {i:2d}: {status} - {test_case['description']}")
        print(f"         Expected: {test_case['expected']}, Got: {result}")
        
        if not passed:
            all_passed = False
            print(f"         Text: {test_case['text'][:100]}...")
        
        print()
    
    print("=" * 60)
    if all_passed:
        print("🎉 ALL TESTS PASSED! The classification fix is working correctly.")
    else:
        print("❌ Some tests failed. Please review the patterns.")
    print("=" * 60)
    
    return all_passed

if __name__ == "__main__":
    test_claim_acknowledgment_classification()