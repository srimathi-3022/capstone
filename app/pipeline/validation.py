import re
from datetime import datetime

def normalize_date(date_str):
    """
    Attempts to normalize various date strings into YYYY-MM-DD.
    Returns (normalized_str, is_valid, error_reason)
    """
    if not date_str:
        return None, False, "Date is empty"
        
    date_str = str(date_str).strip()
    
    # Common patterns
    formats_to_try = [
        "%m/%d/%Y",
        "%m-%d-%Y",
        "%Y-%m-%d",
        "%m/%d/%y",
        "%m-%d-%y",
        "%m%d%y",
        "%m%d%Y"
    ]
    
    for fmt in formats_to_try:
        try:
            dt = datetime.strptime(date_str, fmt)
            # Make sure year is sane if parsed from 2-digit
            if dt.year < 100:
                dt = dt.replace(year=dt.year + 2000)
            return dt.strftime("%Y-%m-%d"), True, None
        except ValueError:
            continue
            
    # Try custom regex for messy OCR (e.g. 01 07 2025)
    match = re.search(r'(\d{1,2})[\s\.\\](\d{1,2})[\s\.\\](\d{2,4})', date_str)
    if match:
        m, d, y = match.groups()
        if len(y) == 2:
            y = "20" + y
        try:
            dt = datetime(int(y), int(m), int(d))
            return dt.strftime("%Y-%m-%d"), True, None
        except ValueError:
            pass
            
    return date_str, False, f"Could not parse date format: {date_str}"


def normalize_amount(amount_str):
    """
    Strips currency symbols and commas. Ensures it's a valid float.
    Returns (normalized_str, is_valid, error_reason)
    """
    if not amount_str:
        return None, False, "Amount is empty"
        
    clean_str = str(amount_str).replace('$', '').replace(',', '').strip()
    
    # Sometimes OCR puts spaces or extra dots
    clean_str = re.sub(r'[^\d\.-]', '', clean_str)
    
    try:
        val = float(clean_str)
        return f"{val:.2f}", True, None
    except ValueError:
        return amount_str, False, f"Invalid amount format: {amount_str}"


def calculate_field_score(original_value: str, raw_text: str) -> float:
    """
    Calculates an evidence-based reliability score (0.0 to 1.0)
    by checking if the heavily normalized original value exists in the normalized raw text.
    """
    if not original_value or str(original_value).strip() == "":
        return 0.0
        
    if not raw_text:
        return 0.0
        
    # Remove all non-alphanumeric chars and convert to lowercase for robust matching
    clean_val = re.sub(r'[\W_]+', '', str(original_value)).lower()
    clean_text = re.sub(r'[\W_]+', '', str(raw_text)).lower()
    
    if not clean_val:
        return 0.0
        
    if clean_val in clean_text:
        return 1.0
    return 0.0


def clean_patient_name(name_str):
    if not name_str:
        return name_str
    name_str = str(name_str).strip()
    name_str = re.sub(r'\(?\d{3}\)?[\s\-]?\d{3}[\s\-]?\d{4}', '', name_str)
    name_str = re.sub(r'\d+\s+[A-Za-z\s]+(?:St|Ave|Rd|Blvd|Ln|Dr|Way|Court|Ct|Circle|Cir)\b.*', '', name_str, flags=re.IGNORECASE)
    name_str = re.sub(r'\b(?:DOB|DOCTOR|FACILITY|PHONE):.*', '', name_str, flags=re.IGNORECASE)
    return name_str.split('\n')[0].strip()

def validate_claim_data(extracted_claims: list, raw_text: str = "") -> list:
    """
    Validates and normalizes a list of extracted claims.
    Mutates the dictionaries in place by adding a 'validation' object and 'field_scores'.
    """
    if not isinstance(extracted_claims, list):
        # Handle case where single object is passed
        extracted_claims = [extracted_claims]
        
    global_last_date = None

    for claim in extracted_claims:
        if not isinstance(claim, dict):
            continue
            
        claim_errors = {}
        claim_scores = {}
        
        # 1. Validate mandatory claim fields
        mandatory_claim_fields = {
            "Patient": "Patient ID",
            "Patient Name": "Patient Name",
            "Doctor": "Doctor"
        }
        
        for field, label in mandatory_claim_fields.items():
            val = claim.get(field)
            if not val and field == "Patient Name":
                val = claim.get("Patient_Name")
                
            if field == "Patient Name" and val:
                val = clean_patient_name(val)
                claim["Patient Name"] = val
                
            claim_scores[field] = calculate_field_score(val, raw_text)
                
            if not val or str(val).strip() == "":
                claim_errors[field] = f"Missing mandatory field: {label}"
        
        claim["validation"] = {
            "isValid": len(claim_errors) == 0,
            "errors": claim_errors,
            "warnings": {},
            "field_scores": claim_scores
        }
        
        # 2. Validate procedures
        procedures = claim.get("Procedures", [])
        if not isinstance(procedures, list):
            procedures = []
            
        for proc in procedures:
            if not isinstance(proc, dict):
                continue
                
            proc_errors = {}
            proc_scores = {}
            
            # Simple fields scoring and validation
            for simple_field in ["Procedure", "Dx1", "Units"]:
                val = proc.get(simple_field)
                proc_scores[simple_field] = calculate_field_score(val, raw_text)
                
            if not proc.get("Procedure") or str(proc.get("Procedure")).strip() == "":
                proc_errors["Procedure"] = "Missing mandatory Procedure code"
                
            if not proc.get("Dx1") or str(proc.get("Dx1")).strip() == "":
                proc_errors["Dx1"] = "Missing primary diagnosis code (Dx1)"
                
            # Date normalization and validation
            serv_from = proc.get("ServFrom")
            
            # Forward-fill date if missing
            if (not serv_from or str(serv_from).strip() == "") and global_last_date:
                serv_from = global_last_date
                proc["ServFrom"] = serv_from
                
            proc_scores["ServFrom"] = calculate_field_score(serv_from, raw_text)
            
            if serv_from and str(serv_from).strip() != "":
                norm_date, is_valid, err = normalize_date(serv_from)
                if is_valid:
                    proc["ServFrom"] = norm_date
                    global_last_date = norm_date
                else:
                    proc_errors["ServFrom"] = err
            else:
                proc_errors["ServFrom"] = "Missing mandatory Service Date (ServFrom)"
                
            thru = proc.get("Thru")
            proc_scores["Thru"] = calculate_field_score(thru, raw_text)
            if thru and str(thru).strip() != "":
                norm_date, is_valid, err = normalize_date(thru)
                if is_valid:
                    proc["Thru"] = norm_date
                else:
                    proc_errors["Thru"] = err
            # Aggressive cleanup of Dx fields: skip diagnosis text, keep only ICD codes
            all_icds = []
            for j in range(1, 13):
                dx_key = f"Dx{j}"
                if dx_key in proc and proc[dx_key]:
                    val = str(proc[dx_key]).strip()
                    if val:
                        icds = re.findall(r'\b([A-Z]\d[A-Z0-9][A-Z0-9\.]*)\b', val, re.IGNORECASE)
                        for icd in icds:
                            if icd.upper() not in all_icds:
                                all_icds.append(icd.upper())
                    proc[dx_key] = ""  # Clear the old value
            
            # Reassign cleanly and sequentially
            for j, icd in enumerate(all_icds):
                if j < 12:
                    proc[f"Dx{j+1}"] = icd
                    
            if not proc.get("Dx1") or str(proc.get("Dx1")).strip() == "":
                proc_errors["Dx1"] = "Missing primary diagnosis code (Dx1)"
                
            # Amount normalization and validation
            amount = proc.get("Amount")
            proc_scores["Amount"] = calculate_field_score(amount, raw_text)
            if amount:
                norm_amt, is_valid, err = normalize_amount(amount)
                if is_valid:
                    proc["Amount"] = norm_amt
                else:
                    proc_errors["Amount"] = err
            else:
                proc_errors["Amount"] = "Missing mandatory Amount"
                
            proc["validation"] = {
                "isValid": len(proc_errors) == 0,
                "errors": proc_errors,
                "warnings": {},
                "field_scores": proc_scores
            }
            
            # If any procedure is invalid, the parent claim is invalid
            if not proc["validation"]["isValid"]:
                claim["validation"]["isValid"] = False

    return extracted_claims
