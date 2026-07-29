import re
from datetime import datetime


def validate_claim(claim_data):
    """
    Validates claim data with mandatory field checks, format validation,
    and logical validation.
    
    Returns dict with status, missing fields, invalid fields, and human-readable errors.
    """
    missing_fields = []
    invalid_fields = []
    human_readable_errors = []
    
    # Mandatory fields to check
    mandatory_fields = [
        "patient.patientId",
        "patient.name",
        "patient.age",
        "patient.gender",
        "patient.phone",
        "patient.address",
        "nominee.name",
        "nominee.relationship",
        "nominee.age",
        "nominee.phone",
        "nominee.address",
        "policy.policyNumber",
        "policy.provider",
        "policy.policyType",
        "hospital.hospitalName",
        "hospital.doctorName",
        "hospital.admissionDate",
        "hospital.dischargeDate",
        "diagnosis.primaryDiagnosis",
        "diagnosis.secondaryDiagnosis",
        "billing.billAmount",
        "billing.claimAmount"
    ]
    
    # Check mandatory fields
    for field_path in mandatory_fields:
        if not _get_nested_value(claim_data, field_path):
            missing_fields.append(field_path)
            human_readable_errors.append(f"Missing required field: {field_path}")
    
    # Format validation - date fields (YYYY-MM-DD)
    date_pattern = re.compile(r'^\d{4}-\d{2}-\d{2}$')
    
    admission_date = _get_nested_value(claim_data, "hospital.admissionDate")
    discharge_date = _get_nested_value(claim_data, "hospital.dischargeDate")
    
    if admission_date and not date_pattern.match(str(admission_date)):
        invalid_fields.append("hospital.admissionDate")
        human_readable_errors.append("Admission date must be in YYYY-MM-DD format")
        
    if discharge_date and not date_pattern.match(str(discharge_date)):
        invalid_fields.append("hospital.dischargeDate")
        human_readable_errors.append("Discharge date must be in YYYY-MM-DD format")
    
    # Format validation - numeric amounts
    bill_amount = _get_nested_value(claim_data, "billing.billAmount")
    claim_amount = _get_nested_value(claim_data, "billing.claimAmount")
    
    if bill_amount and not _is_valid_amount(bill_amount):
        invalid_fields.append("billing.billAmount")
        human_readable_errors.append("Bill amount must be numeric")
        
    if claim_amount and not _is_valid_amount(claim_amount):
        invalid_fields.append("billing.claimAmount")
        human_readable_errors.append("Claim amount must be numeric")
    
    # Logical validation - discharge date should not be before admission date
    if (admission_date and discharge_date and 
        date_pattern.match(str(admission_date)) and 
        date_pattern.match(str(discharge_date))):
        
        try:
            admission_dt = datetime.strptime(str(admission_date), "%Y-%m-%d")
            discharge_dt = datetime.strptime(str(discharge_date), "%Y-%m-%d")
            
            if discharge_dt < admission_dt:
                invalid_fields.append("hospital.dischargeDate")
                human_readable_errors.append("Discharge date cannot be earlier than admission date")
        except ValueError:
            pass  # Already caught in format validation
    
    # Determine status
    if missing_fields:
        status = "incomplete"
    elif invalid_fields:
        status = "invalid"
    else:
        status = "valid"
    
    return {
        "status": status,
        "missingFields": missing_fields,
        "invalidFields": invalid_fields,
        "humanReadableErrors": human_readable_errors
    }


def _get_nested_value(data, field_path):
    """Get value from nested dict using dot notation (e.g., 'patient.name')"""
    if not data:
        return None
        
    keys = field_path.split('.')
    value = data
    
    for key in keys:
        if not isinstance(value, dict) or key not in value:
            return None
        value = value[key]
    
    # Return None for empty strings or None values
    if not value or (isinstance(value, str) and not value.strip()):
        return None
        
    return value


def _is_valid_amount(amount_str):
    """Check if amount string is numeric after removing currency prefixes, symbols and commas"""
    if not amount_str:
        return False
    
    cleaned = str(amount_str).strip()
    
    # First, remove common currency prefixes (case insensitive)
    currency_prefixes = ["INR", "Rs.", "Rs", "USD", "EUR", "GBP"]
    for prefix in currency_prefixes:
        if cleaned.upper().startswith(prefix.upper()):
            cleaned = cleaned[len(prefix):].strip()
            break
    
    # Then remove common currency symbols and formatting
    cleaned = cleaned.replace(',', '').replace('$', '').replace('₹', '').replace('€', '').replace('£', '').strip()
    
    try:
        float(cleaned)
        return True
    except ValueError:
        return False