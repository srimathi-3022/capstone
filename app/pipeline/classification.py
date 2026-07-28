import re
from app.pipeline.ocr import PAGE_SEPARATOR

def classify_documents(text_with_separators):
    # Split by page separator
    if PAGE_SEPARATOR in text_with_separators:
        documents = text_with_separators.split(PAGE_SEPARATOR)
    else:
        # Single document case
        documents = [text_with_separators]
    
    results = []
    
    for i, doc_text in enumerate(documents):
        doc_text = doc_text.strip()
        if not doc_text:
            continue
            
        doc_type = classify_single_document(doc_text)
        
        results.append({
            "document_index": i,
            "document_type": doc_type,
            "text": doc_text
        })
    
    return results

def classify_single_document(text):
    # Get first 500 chars for header analysis
    header = text[:500].upper()
    full_text_upper = text.upper()
    
    # Check for claim form (highest priority)
    if re.search(r'CLAIM\s+FORM|CLAIM\s+ID|INSURANCE\s+CLAIM', header):
        return "claim_form"
    
    # Check for discharge summary
    if (re.search(r'DISCHARGE\s+SUMMARY', full_text_upper) or 
        (re.search(r'DIAGNOSIS', full_text_upper) and 
         re.search(r'DISCHARGE\s+DATE', full_text_upper))):
        return "discharge_summary"
    
    # Check for prescription
    if (re.search(r'PRESCRIPTION|Rx\b', full_text_upper) or
        re.search(r'\d+\s*mg|\d+\s*ml|\d+\s*tablets?|take\s+\d+|dosage', full_text_upper)):
        return "prescription"
    
    # Check for medical report
    if re.search(r'MEDICAL\s+REPORT|LAB\s+RESULTS?|TEST\s+RESULTS?|PATHOLOGY', full_text_upper):
        return "medical_report"
    
    # Check for bill (lower priority to avoid false positives with claim forms)
    if (re.search(r'ITEMIZED\s+CHARGES|BILLING\s+AMOUNT|TOTAL\s+BILL|INVOICE', full_text_upper) and
        not re.search(r'CLAIM\s+FORM|INSURANCE\s+CLAIM', header)):
        return "bill"
    
    return "unknown"


def extract_patient_info(text):
    """Extract patient information from document text."""
    # Try to extract policy number first (more reliable identifier)
    policy_match = re.search(r'Policy\s+(?:No|Number):\s*(.+?)(?:\n|$)', text, re.IGNORECASE)
    policy_no = policy_match.group(1).strip() if policy_match else None
    
    # Try to extract patient name
    name_match = re.search(r'Patient\s+Name:\s*(.+?)(?:\n|$)', text, re.IGNORECASE)
    patient_name = name_match.group(1).strip() if name_match else None
    
    return policy_no, patient_name


def group_by_patient(classified_documents):
    """Group classified documents by patient using two-pass approach."""
    name_groups = {}
    unmatched = []
    
    # First pass: Group by patient name (baseline grouping)
    for doc in classified_documents:
        policy_no, patient_name = extract_patient_info(doc["text"])
        
        if patient_name:
            if patient_name not in name_groups:
                name_groups[patient_name] = {
                    "patient_name": patient_name,
                    "policy_numbers": [],
                    "documents": []
                }
            name_groups[patient_name]["documents"].append(doc)
            
            # Collect policy numbers found in this name group
            if policy_no:
                name_groups[patient_name]["policy_numbers"].append(policy_no)
        else:
            unmatched.append(doc)
    
    # Second pass: Convert to final format with best available patient_key
    final_patients = []
    
    for patient_name, group_data in name_groups.items():
        # Use policy number as patient_key if available, otherwise use patient name
        policy_numbers = group_data["policy_numbers"]
        best_policy = policy_numbers[0] if policy_numbers else None
        
        final_patient = {
            "patient_key": best_policy if best_policy else patient_name,
            "patient_name": patient_name,
            "documents": group_data["documents"]
        }
        final_patients.append(final_patient)
    
    return {
        "patients": final_patients,
        "unmatched": unmatched
    }