#!/usr/bin/env python3
"""
Demo script for testing the SLM-based field extraction system.
This script demonstrates how the extraction system works with sample data.
"""

import json
from app.pipeline.extraction import extract_document, merge_patient_extraction, score_field_evidence

def test_extraction_demo():
    """Demonstrate the extraction system with sample data."""
    
    # Sample claim form text
    sample_claim_text = """
    INSURANCE CLAIM FORM
    
    Claim ID: CLM-2024-001234
    
    PATIENT INFORMATION:
    Name: John Smith
    Patient ID: PAT-12345
    Age: 45
    Gender: Male
    Phone: (555) 123-4567
    Address: 123 Main St, Anytown, ST 12345
    
    NOMINEE INFORMATION:
    Name: Jane Smith
    Relationship: Spouse
    Age: 42
    Phone: (555) 123-4568
    
    POLICY DETAILS:
    Policy Number: POL-789012
    Insurance Provider: ABC Insurance Co.
    Policy Type: Comprehensive Health
    
    HOSPITAL DETAILS:
    Hospital Name: General Medical Center
    Doctor: Dr. Robert Wilson
    Admission Date: 2024-01-15
    Discharge Date: 2024-01-18
    
    DIAGNOSIS:
    Primary: Acute Appendicitis
    Secondary: Mild Dehydration
    
    BILLING:
    Total Bill Amount: $15,750.00
    Claim Amount: $14,200.00
    """
    
    # Sample bill text
    sample_bill_text = """
    MEDICAL BILL - General Medical Center
    
    Patient: John Smith
    Date of Service: 2024-01-15 to 2024-01-18
    
    ITEMIZED CHARGES:
    - Emergency Room Visit: $2,500.00
    - Appendectomy Surgery: $8,500.00
    - Anesthesia Services: $1,200.00
    - Room Charges (3 days): $2,700.00
    - Laboratory Tests: $850.00
    
    TOTAL AMOUNT: $15,750.00
    """
    
    # Sample documents for patient
    sample_documents = [
        {
            "document_type": "claim_form",
            "text": sample_claim_text
        },
        {
            "document_type": "bill", 
            "text": sample_bill_text
        }
    ]
    
    print("=== SLM-Based Field Extraction Demo ===\n")
    
    # Test individual document extraction
    print("1. Testing individual document extraction:")
    print("-" * 50)
    
    for doc in sample_documents:
        print(f"\nExtracting from {doc['document_type']}:")
        extracted = extract_document(doc['document_type'], doc['text'])
        
        if "error" in extracted:
            print(f"Error: {extracted['error']}")
        else:
            print(f"Successfully extracted {len(extracted)} top-level fields")
            # Print a sample of extracted data
            for key, value in list(extracted.items())[:3]:
                print(f"  {key}: {value}")
            if len(extracted) > 3:
                print(f"  ... and {len(extracted) - 3} more fields")
    
    print("\n" + "=" * 60)
    print("2. Testing field evidence scoring:")
    print("-" * 50)
    
    # Test scoring for claim form
    claim_extraction = extract_document("claim_form", sample_claim_text)
    if "error" not in claim_extraction:
        scores = score_field_evidence(claim_extraction, sample_claim_text)
        print(f"Overall evidence score: {scores.get('overallScore', 0):.2f}")
        print("Sample field scores:")
        for field, score in list(scores.items())[:5]:
            if field != "overallScore":
                print(f"  {field}: {score:.2f}")
    
    print("\n" + "=" * 60)
    print("3. Testing patient-level data merging:")
    print("-" * 50)
    
    # Test merging multiple documents for one patient
    merged_claim, extraction_count, empty_count = merge_patient_extraction(sample_documents)
    
    print(f"Extraction results:")
    print(f"  Fields extracted: {extraction_count}")
    print(f"  Empty fields: {empty_count}")
    print(f"  Overall validation score: {merged_claim['validation']['overallScore']:.2f}")
    
    print(f"\nSample merged data:")
    if merged_claim.get("patient", {}).get("name"):
        print(f"  Patient Name: {merged_claim['patient']['name']}")
    if merged_claim.get("hospital", {}).get("hospitalName"):
        print(f"  Hospital: {merged_claim['hospital']['hospitalName']}")
    if merged_claim.get("billing", {}).get("billAmount"):
        print(f"  Bill Amount: {merged_claim['billing']['billAmount']}")
    if merged_claim.get("billing", {}).get("itemizedCharges"):
        print(f"  Itemized Charges: {len(merged_claim['billing']['itemizedCharges'])} items")
    
    print("\n" + "=" * 60)
    print("Demo completed successfully!")
    print("\nNote: This demo uses sample data instead of calling Ollama.")
    print("In production, the system will make API calls to the configured Ollama endpoint.")

if __name__ == "__main__":
    test_extraction_demo()