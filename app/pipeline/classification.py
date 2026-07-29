import re
from app.pipeline.ocr import PAGE_SEPARATOR

def extract_document_name(text):
    """Extract the document title/heading from the first few lines."""
    lines = text.strip().split('\n')[:10]  # Check first 10 lines
    
    # Known document title patterns
    title_patterns = [
        r'HOSPITAL\s+INSURANCE\s+CLAIM\s+FORM',r'HOSPITAL\s+BILL',
        r'MEDICAL\s+BILL',r'DISCHARGE\s+SUMMARY',
        r'PRESCRIPTION',r'MEDICAL\s+REPORT',
        r'CLAIM\s+ACKNOWLEDGMENT\s+SHEET',
        r'LAB\s+RESULTS?',r'TEST\s+RESULTS?'
    ]
    
    # Look for exact title matches first
    for line in lines:
        line_upper = line.strip().upper()
        for pattern in title_patterns:
            if re.search(pattern, line_upper):
                return line.strip()
    
    # Look for ALL CAPS titles (common formatting)
    for line in lines:
        line_stripped = line.strip()
        if (len(line_stripped) > 5 and 
            line_stripped.isupper() and 
            not line_stripped.isdigit() and
            re.search(r'[A-Z]{3,}', line_stripped)):
            return line_stripped
    
    # Look for centered text (titles are often centered)
    for line in lines:
        line_stripped = line.strip()
        if (len(line_stripped) > 5 and 
            len(line) - len(line_stripped) > 10 and  # Significant leading whitespace
            not line_stripped.isdigit()):
            return line_stripped
    
    # Fallback to first non-empty line
    for line in lines:
        line_stripped = line.strip()
        if line_stripped and len(line_stripped) > 3:
            return line_stripped
    
    return "Untitled Document"


def has_document_title(text):
    """Check if text starts with a recognizable document title using same logic as classify_single_document."""
    return classify_single_document(text) != "unknown"


def merge_continuation_pages(documents):
    """Merge continuation pages (without titles) into their parent documents."""
    if not documents:
        return documents
    
    merged = []
    current_doc = None
    
    for doc in documents:
        # Skip completely empty documents
        if not doc['text'].strip():
            continue
            
        if has_document_title(doc['text']):
            # This is a new document with a title
            if current_doc:
                merged.append(current_doc)
            current_doc = doc.copy()
        else:
            # This is a continuation page
            if current_doc:
                # Merge into the current document
                current_doc['text'] += '\n\n' + doc['text']
            else:
                # No previous document to merge into, treat as standalone
                merged.append(doc)
    
    # Don't forget the last document
    if current_doc:
        merged.append(current_doc)
    
    return merged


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
        document_name = extract_document_name(doc_text)
        
        results.append({
            "document_index": i,
            "document_type": doc_type,
            "document_name": document_name,
            "text": doc_text
        })
    
    # Merge continuation pages before returning
    merged_results = merge_continuation_pages(results)
    
    # Update document indices after merging
    for i, doc in enumerate(merged_results):
        doc["document_index"] = i
    
    return merged_results

def classify_single_document(text):
    # Get first 500 chars for header analysis
    header = text[:500].upper()
    full_text_upper = text.upper()
    
    # Check for claim form (highest priority)
    if re.search(r'CLAIM\s+FORM|CLAIM\s+ID|INSURANCE\s+CLAIM|CLAIM\s+ACKNOWLEDGMENT|ACKNOWLEDGMENT\s+SHEET|TPA|THIRD\s+PARTY\s+ADMINISTRATOR|HEALTH\s+SERVICES|POLICY\s+(?:NO|NUMBER)', header):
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
    
    # Check for bill (improved detection)
    if (re.search(r'MEDICAL\s+BILL|HOSPITAL\s+BILL|BILLING|ITEMIZED\s+CHARGES|BILLING\s+AMOUNT|TOTAL\s+BILL|INVOICE', full_text_upper) and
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