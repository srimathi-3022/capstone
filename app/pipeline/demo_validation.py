#!/usr/bin/env python3
"""
Demonstration of the new comprehensive claim validation
Shows how a typical claim like Priya Suresh will be validated
"""

from validation import validate_claim

def demo_priya_suresh_claim():
    """Demo validation for a typical partially-filled claim"""
    print("=== COMPREHENSIVE CLAIM VALIDATION DEMO ===")
    print("Testing: Priya Suresh-like claim with partial information")
    print()
    
    # Typical claim with only basic information extracted
    claim_data = {
        "patient": {
            "patientId": "",        # Missing
            "name": "Priya Suresh", 
            "age": "",              # Missing
            "gender": "",           # Missing
            "phone": "",            # Missing
            "address": ""           # Missing
        },
        "nominee": {
            "name": "",             # Missing
            "relationship": "",     # Missing
            "age": "",              # Missing
            "phone": "",            # Missing
            "address": ""           # Missing
        },
        "policy": {
            "policyNumber": "POL123456",
            "provider": "",         # Missing
            "policyType": ""        # Missing
        },
        "hospital": {
            "hospitalName": "City Hospital",
            "doctorName": "",       # Missing
            "admissionDate": "2024-01-15",
            "dischargeDate": "2024-01-20"
        },
        "diagnosis": {
            "primaryDiagnosis": "Diabetes",
            "secondaryDiagnosis": ""  # Missing
        },
        "billing": {
            "billAmount": "INR 38,000",
            "claimAmount": ""       # Missing
        }
    }
    
    # Run validation
    result = validate_claim(claim_data)
    
    # Display results
    print(f"🔍 VALIDATION RESULT:")
    print(f"Status: {result['status']}")
    print(f"Total missing fields: {len(result['missingFields'])}")
    print(f"Total invalid fields: {len(result['invalidFields'])}")
    print()
    
    print("📋 MISSING FIELDS:")
    for i, field in enumerate(result['missingFields'], 1):
        print(f"  {i:2d}. {field}")
    print()
    
    print("❌ HUMAN READABLE ERRORS:")
    for i, error in enumerate(result['humanReadableErrors'][:10], 1):  # Show first 10
        print(f"  {i:2d}. {error}")
    if len(result['humanReadableErrors']) > 10:
        print(f"     ... and {len(result['humanReadableErrors']) - 10} more")
    print()
    
    print("🏥 PROCESSING STATUS:")
    if result['status'] == 'valid':
        print("  ✅ Would be set to: COMPLETED")
    elif result['status'] in ['incomplete', 'invalid']:
        print("  ⚠️  Would be set to: UNDER REVIEW")
    print()
    
    print("📊 SUMMARY:")
    print(f"  • Old validation (5 fields): Would likely be 'valid' -> COMPLETED")
    print(f"  • New validation (22 fields): {result['status']} -> UNDER REVIEW")
    print(f"  • Fields missing: {len(result['missingFields'])}/22 mandatory fields")
    print(f"  • Much more thorough validation ensuring complete claim data")

if __name__ == "__main__":
    demo_priya_suresh_claim()