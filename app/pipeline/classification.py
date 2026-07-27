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