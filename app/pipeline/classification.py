import re
from app.pipeline.ocr import PAGE_SEPARATOR

async def classify_documents(text_with_separators):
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
    
    # Check for claim form
    if re.search(r'CLAIM\s+FORM|CLAIM\s+ID|INSURANCE\s+CLAIM', header):
        return "charge_posting"
        
    # Check for copay log
    if (re.search(r'ACCOUNTS\s+RECEIVABLES|COPAY\s+LOG', full_text_upper) or
        (re.search(r'ACCOUNT', full_text_upper) and 
         re.search(r'INS\b|INSURANCE', full_text_upper) and 
         re.search(r'CASH', full_text_upper) and 
         (re.search(r'CREDIT\s+CARD', full_text_upper) or re.search(r'CC\b', full_text_upper)) and 
         re.search(r'CHECK', full_text_upper))):
        return "copay_log"

    # Check for demographic sheet
    if (re.search(r'PATIENT\s+INFORMATION', full_text_upper) and 
        re.search(r'GUARANTOR', full_text_upper) and 
        re.search(r'INSURANCE', full_text_upper)):
        return "charge_posting"
        
    # Check for face sheet
    if (re.search(r'FACE\s*SHEET', full_text_upper) or 
        re.search(r'ADMISSION\s*RECORD', full_text_upper) or
        (re.search(r'PATIENT\s+NUMBER', full_text_upper) and 
         re.search(r'GUARANTOR', full_text_upper) and 
         re.search(r'ADMITTING\s+DIAGNOSIS', full_text_upper))):
        return "charge_posting"

    # Check for charge posting (standard tabular)
    if (re.search(r'PATIENT:', full_text_upper) and 
        re.search(r'DOCTOR:', full_text_upper) and 
        re.search(r'PROCEDURE\s+SERVFROM\s+THRU', full_text_upper)):
        return "charge_posting"
        
    # Check for Superbill format (also treated as charge posting)
    if "ENCOUNTER SUPERBILL" in full_text_upper or re.search(r'CHARGES\s*:', full_text_upper):
        return "charge_posting"
    
    # Reconciliation Report (charge-posting format from practice management systems)
    if re.search(r'RECONCILIATION\s+REPORT', full_text_upper):
        return "charge_posting"
    
    # EOB / Remittance Advice — map to payment posting
    if (re.search(r'REMITTANCE\s+ADVICE|EXPLANATION\s+OF\s+BENEFIT', full_text_upper) or
        re.search(r'CONTRACTUAL\s+(ADJUST|AMOUNT|OR\s+WRITE.?OFF)|WRITE.?OFF', full_text_upper) or
        re.search(r'CHECK/EFT|CHECK AMOUNT|CHECK\s+NUMBER|PAYER\s+NAME.*PROVIDER|INSURANCE\s+COMPANY', full_text_upper, re.DOTALL)):
        return "eob"
    

    
    # Check for patient list
    if re.search(r'PRINTED\s+PATIEN.\s+LIST', full_text_upper) or re.search(r'PATIEN.\s+LIST', full_text_upper):
        return "patient_list"

    # Check for physician rounds report
    if re.search(r'PHYSICIAN\s+ROUNDS\s+REPORT', full_text_upper):
        return "rounds_report"
    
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