import json
import re
import httpx
from app.config import get_settings
from app.pipeline.validation import normalize_date

def heuristic_extract_recon_report(text: str) -> list:
    lines = [line.strip() for line in text.split('\n') if line.strip()]
    
    claims = []
    current_patient = None
    global_date = ""
    passed_exported = False
    
    # REGEX PATTERNS EXPLAINED:
    # NAME_RE: Matches 'LASTNAME, FIRSTNAME' format (all caps with comma separator)
    NAME_RE = re.compile(r'^([A-Z][A-Z\s]+,\s+[A-Z][A-Z\s]+)$')
    # CHARTNO_RE: Matches exactly 4 to 6 digits, typically used for Medical Record Numbers (MRN)
    CHARTNO_RE = re.compile(r'^\d{4,6}$')
    # CPT_RE: Matches standard 5-character medical procedure codes (e.g., 99213) and HCPCS codes (e.g., J0702, 80061QW)
    CPT_RE = re.compile(r'^([A-Z0-9]{4,6}(?:QW)?)$')
    # UNITS_RE: Matches '1 unit', '2 units', etc., to extract procedure quantities
    UNITS_RE = re.compile(r'^(\d+)\s+units?$', re.IGNORECASE)
    # ICD_RE: Matches standard ICD-10 Diagnosis codes (Letter followed by digits and optional decimals, e.g., Z00.00)
    ICD_RE = re.compile(r'^[A-Z]\d[A-Z0-9\.]+$')
    # DATE_RE: Matches standard US dates (MM/DD/YYYY or M/D/YY)
    DATE_RE = re.compile(r'^\d{1,2}/\d{1,2}/\d{2,4}$')
    
    expecting_chart = False
    
    for i, line in enumerate(lines):
        if not global_date and DATE_RE.match(line):
            global_date = line
        # Match patient name (must be followed by chart number usually, but sometimes not immediately)
        # Avoid lines that contain 'DATE' or 'NAME' or 'REPORT'
        if NAME_RE.match(line) and 'DATE' not in line and 'NAME' not in line and 'REPORT' not in line:
            current_patient = {
                "Patient": "",
                "Patient Name": line,
                "Doctor": "",
                "Facility": "",
                "Refer Dr": "",
                "Procedures": []
            }
            claims.append(current_patient)
            expecting_chart = True
            passed_exported = False
            continue
            
        if current_patient and expecting_chart and CHARTNO_RE.match(line):
            current_patient["Patient"] = line
            expecting_chart = False
            continue
            
        if current_patient:
            if line in ["CLOSED", "OPEN", "EXPORTED"]:
                passed_exported = True
                continue
                
            # We are inside a patient block.
            # E.g. "3288F Fall Risk Assessment 1 units Z00.00"
            # But the Textract output has these on separate lines.
            
            if CPT_RE.match(line):
                # If it's a 4-6 digit number, it could be a chart number.
                # However, chart number is only parsed ONCE per patient right after the name.
                if expecting_chart and CHARTNO_RE.match(line):
                    # It's actually the chart number, let it be handled above.
                    pass
                elif not passed_exported:
                    # It is an EMCode in the header before the CPTs start. Skip it.
                    continue
                else:
                    proc_obj = {
                        "Procedure": line,
                        "ServFrom": global_date,
                        "Thru": "",
                        "Units": "1", # Default
                        "Amount": ""
                    }
                    current_patient["Procedures"].append(proc_obj)
                    continue
                
            # Match units
            units_match = UNITS_RE.match(line)
            if current_patient["Procedures"] and units_match:
                current_patient["Procedures"][-1]["Units"] = units_match.group(1)
                continue
                
            # Match ICDs
            icds = re.findall(r'\b([A-Z]\d[A-Z0-9][A-Z0-9\.]*)\b', line, re.IGNORECASE)
            if current_patient["Procedures"] and icds:
                proc = current_patient["Procedures"][-1]
                for icd in icds:
                    # Find next open Dx slot
                    for j in range(1, 13):
                        key = f"Dx{j}"
                        if not proc.get(key):
                            proc[key] = icd
                            break
                continue
                
    # Clean up procedures that are just EMCodes with no units and no ICDs explicitly attached
    # Wait, EMCode usually has "1 units" attached if it's billable, or maybe not.
    # Actually, returning all found CPTs is safer.
    return claims


def heuristic_extract_superbill(text: str) -> list:
    results = []
    tokens = text.split()
    
    i = 0
    current_patient = None
    
    while i < len(tokens):
        token = tokens[i]
        
        # Match "PATIENT:" or fallback for Sunshine clinic: "Stmt/Date of Birth" followed by Name?
        # Actually, let's keep it simple and robust based on standard "PATIENT:"
        if token.upper() == "PATIENT:":
            if current_patient:
                results.append(current_patient)
            
            i += 1
            name_tokens = []
            patient_id = ""
            
            # Read until we hit a DOB date or insurance
            while i < len(tokens):
                t_upper = tokens[i].upper()
                if t_upper in ["DOCTOR:", "DOB:", "FACILITY:", "PROCEDURE"]:
                    break
                
                # Check for DOB e.g. 12/25/69
                if re.match(r'^\d{2}/\d{2}/\d{2,4},?$', tokens[i]):
                    search_idx = i
                    while search_idx < min(i + 15, len(tokens)):
                        if tokens[search_idx].startswith('#'):
                            patient_id = tokens[search_idx].strip('#,')
                            break
                        search_idx += 1
                    break
                    
                if t_upper in ["INSURE:", "ADDRESS:", "PHONE:"] or re.match(r'^\d{5}$', tokens[i]):
                    break
                    
                name_tokens.append(tokens[i])
                i += 1
                
            if name_tokens and name_tokens[-1] in ["-", "+"]:
                name_tokens.pop()
            patient_name = " ".join(name_tokens).strip(" ,-+")
            
            # Skip remaining demographics until we find a procedure code
            while i < len(tokens):
                t_up = tokens[i].upper()
                if t_up in ["DOCTOR:", "DOB:", "FACILITY:", "PATIENT:", "PROCEDURE"]:
                    break
                if bool(re.match(r'^[A-Z0-9]{5}$', t_up)) and t_up not in ["PRINT", "PAGES", "DATES"]:
                    next_is_date = (i + 1 < len(tokens)) and bool(re.match(r'^(\d{4}-\d{2}-\d{2}|\d{2}/\d{2}/\d{4})$', tokens[i+1]))
                    if not next_is_date and (i + 2 < len(tokens)) and bool(re.match(r'^[A-Z0-9]{2}$', tokens[i+1])) and bool(re.match(r'^(\d{4}-\d{2}-\d{2}|\d{2}/\d{2}/\d{4})$', tokens[i+2])):
                        next_is_date = True
                    if next_is_date:
                        break # Found start of procedures
                i += 1
            
            current_patient = {
                "Patient": patient_id,
                "Patient Name": patient_name,
                "Doctor": "",
                "Facility": "",
                "Refer Dr": "",
                "Procedures": []
            }
            continue
            
        elif token.upper() == "DOCTOR:":
            i += 1
            doc_tokens = []
            while i < len(tokens) and tokens[i].upper() not in ["FACILITY:", "REFER", "PATIENT:"]:
                doc_tokens.append(tokens[i])
                i += 1
            if current_patient:
                current_patient["Doctor"] = " ".join(doc_tokens)
            continue
            
        elif token.upper() == "FACILITY:":
            i += 1
            fac_tokens = []
            while i < len(tokens) and tokens[i].upper() not in ["REFER", "PATIENT:"]:
                fac_tokens.append(tokens[i])
                i += 1
            if current_patient:
                current_patient["Facility"] = " ".join(fac_tokens)
            continue
            
        is_proc_header = (token.upper() == "PROCEDURE")
        is_proc_code_start = False
        if not is_proc_header:
            is_proc_code_start = bool(re.match(r'^[A-Z0-9]{5}$', token.upper())) and token.upper() not in ["PRINT", "PAGES", "DATES"]
            is_next_date_start = (i + 1 < len(tokens)) and bool(re.match(r'^(\d{4}-\d{2}-\d{2}|\d{2}/\d{2}/\d{4})$', tokens[i+1]))
            if not is_next_date_start and (i + 2 < len(tokens)) and bool(re.match(r'^[A-Z0-9]{2}$', tokens[i+1])) and bool(re.match(r'^(\d{4}-\d{2}-\d{2}|\d{2}/\d{2}/\d{4})$', tokens[i+2])):
                is_next_date_start = True
            is_proc_code_start = is_proc_code_start and is_next_date_start
            
        if is_proc_header or is_proc_code_start:
            if not current_patient:
                current_patient = {
                    "Patient": "",
                    "Patient Name": "",
                    "Doctor": "",
                    "Facility": "",
                    "Refer Dr": "",
                    "Procedures": []
                }
            if is_proc_header:
                i += 1
                
            while i < len(tokens):
                if tokens[i].upper() == "PATIENT:":
                    break
                
                is_proc_code = bool(re.match(r'^[A-Z0-9]{5}$', tokens[i].upper())) and tokens[i].upper() not in ["PRINT", "PAGES", "DATES"]
                is_next_date = (i + 1 < len(tokens)) and bool(re.match(r'^(\d{4}-\d{2}-\d{2}|\d{2}/\d{2}/\d{4})$', tokens[i+1]))
                has_modifier = False
                if not is_next_date and (i + 2 < len(tokens)) and bool(re.match(r'^[A-Z0-9]{2}$', tokens[i+1])) and bool(re.match(r'^(\d{4}-\d{2}-\d{2}|\d{2}/\d{2}/\d{4})$', tokens[i+2])):
                    is_next_date = True
                    has_modifier = True
                
                if is_proc_code and is_next_date:
                    proc = {
                        "Procedure": f"{tokens[i]} {tokens[i+1]}" if has_modifier else tokens[i],
                        "ServFrom": tokens[i+2] if has_modifier else tokens[i+1],
                        "Thru": "",
                        "Units": "",
                        "Amount": ""
                    }
                    i += 3 if has_modifier else 2
                    
                    if i < len(tokens) and re.match(r'^(\d{4}-\d{2}-\d{2}|\d{2}/\d{2}/\d{4})$', tokens[i]):
                        proc["Thru"] = tokens[i]
                        i += 1
                        
                    def is_number(s):
                        return bool(re.match(r'^-?\d+(\.\d+)?$', s))
                        
                    nums = []
                    while i < len(tokens) and is_number(tokens[i]):
                        nums.append(tokens[i])
                        i += 1
                        
                    if len(nums) == 1:
                        proc["Units"] = nums[0]
                    elif len(nums) >= 2:
                        proc["Units"] = nums[0]
                        proc["Amount"] = nums[1]
                        
                    dx_idx = 1
                    while i < len(tokens):
                        if tokens[i].upper() == "PATIENT:":
                            break
                        
                        next_is_proc_code = bool(re.match(r'^[A-Z0-9]{5}$', tokens[i].upper())) and tokens[i].upper() not in ["PRINT", "PAGES", "DATES"]
                        next_is_date = (i + 1 < len(tokens)) and bool(re.match(r'^(\d{4}-\d{2}-\d{2}|\d{2}/\d{2}/\d{4})$', tokens[i+1]))
                        if not next_is_date and (i + 2 < len(tokens)) and bool(re.match(r'^[A-Z0-9]{2}$', tokens[i+1])) and bool(re.match(r'^(\d{4}-\d{2}-\d{2}|\d{2}/\d{2}/\d{4})$', tokens[i+2])):
                            next_is_date = True
                        if next_is_proc_code and next_is_date:
                            break
                            
                        if re.match(r'^[A-Z]\d[A-Z0-9\.]*$', tokens[i].upper()):
                            proc[f"Dx{dx_idx}"] = tokens[i]
                            dx_idx += 1
                        i += 1
                        
                    current_patient["Procedures"].append(proc)
                else:
                    i += 1
            continue
            
        i += 1
        
    if current_patient:
        results.append(current_patient)
        
    # Sunshine Clinic Fallback if PATIENT: was not found
    if not results:
        # Regex spatial fallback for Sunshine Clinic
        lines = [line.strip() for line in text.split('\n') if line.strip()]
        current_patient = None
        
        for idx, line in enumerate(lines):
            if "Doctor" in line and idx + 2 < len(lines):
                # Next lines might contain the patient name
                pass
            # Just look for procedure pattern as a fallback
            if re.match(r'^[A-Z0-9]{5}$', line) and idx + 1 < len(lines) and re.match(r'\d{2}/\d{2}/\d{4}', lines[idx+1]):
                if not current_patient:
                    current_patient = {
                        "Patient": "",
                        "Patient Name": "Unknown Patient",
                        "Doctor": "",
                        "Facility": "",
                        "Refer Dr": "",
                        "Procedures": []
                    }
                    results.append(current_patient)
                    
                proc = {
                    "Procedure": line,
                    "ServFrom": lines[idx+1],
                    "Thru": "",
                    "Units": "1",
                    "Amount": ""
                }
                # Look for ICDs
                for j in range(idx+2, min(idx+10, len(lines))):
                    if re.match(r'^[A-Z]\d{2}(?:\.\d+)?$', lines[j]):
                        proc["Dx1"] = lines[j]
                        break
                current_patient["Procedures"].append(proc)

    return results

def heuristic_extract_encounter_superbill(text: str) -> list:
    """Extracts data from Encounter Superbill format."""
    results = []
    
    # Extract Patient Level Info
    patient_name_match = re.search(r'Patient\s+Name:\s*(.+)', text, re.IGNORECASE)
    service_date_match = re.search(r'Service\s+Date:\s*(.+)', text, re.IGNORECASE)
    physician_match = re.search(r'Physician\s+Name:\s*(.+)', text, re.IGNORECASE)
    mrn_match = re.search(r'(?:MRN|Chart\s*No|Chart\s*#)\s*:\s*(\w+)', text, re.IGNORECASE)
    
    if not patient_name_match:
        return []
        
    patient_name = patient_name_match.group(1).strip()
    patient_name = re.sub(r'\b(?:Phone|MRN|DOB).*', '', patient_name, flags=re.IGNORECASE).strip()
    
    service_date = service_date_match.group(1).strip() if service_date_match else ""
    physician = physician_match.group(1).strip() if physician_match else ""
    physician = re.sub(r'\b(?:Room|Location).*', '', physician, flags=re.IGNORECASE).strip()
    
    mrn = mrn_match.group(1).strip() if mrn_match else ""
    
    patient = {
        "Patient": mrn,
        "Patient Name": patient_name,
        "Doctor": physician,
        "Facility": "",
        "Refer Dr": "",
        "Procedures": []
    }
    
    lines = [line.strip() for line in text.split('\n') if line.strip()]
    in_charges = False
    current_proc = None
    
    for line in lines:
        if "Charges:" in line or "CPT Code" in line:
            in_charges = True
            continue
            
        if "Diagnoses:" in line or ("Code:" in line and "Injury/Accident" in line):
            in_charges = False
            continue
            
        if in_charges:
            # Look for CPT code: 5 alphanumeric starting with letter or number
            cpt_match = re.match(r'^([A-Z0-9]{5})\b', line)
            if cpt_match:
                if current_proc:
                    patient["Procedures"].append(current_proc)
                
                cpt_code = cpt_match.group(1)
                current_proc = {
                    "Procedure": cpt_code,
                    "ServFrom": service_date,
                    "Thru": "",
                    "Units": "1",
                    "Amount": "",
                    "Dx1": ""
                }
                
                # Extract Units if on the same line
                units_match = re.search(r'\b(\d+)\s*units?', line, re.IGNORECASE)
                if units_match:
                    current_proc["Units"] = units_match.group(1)
                    
                # Extract Dx if on the same line (e.g. Z00.00, N40.1, R05.1, I10)
                icds = re.findall(r'\b([A-Z]\d[A-Z0-9][A-Z0-9\.]*)\b', line, re.IGNORECASE)
                if icds:
                    for icd in icds:
                        for j in range(1, 13):
                            key = f"Dx{j}"
                            if not current_proc.get(key):
                                current_proc[key] = icd
                                break
                    
            elif current_proc:
                # Continuation lines
                if re.search(r'\b(\d+)\s*units?', line, re.IGNORECASE):
                    current_proc["Units"] = re.search(r'\b(\d+)\s*units?', line, re.IGNORECASE).group(1)
                elif re.match(r'^\d+\.\d{2}$', line):
                    current_proc["Amount"] = line
                else:
                    icds = re.findall(r'\b([A-Z]\d[A-Z0-9][A-Z0-9\.]*)\b', line, re.IGNORECASE)
                    if icds:
                        for icd in icds:
                            for j in range(1, 13):
                                key = f"Dx{j}"
                                if not current_proc.get(key):
                                    current_proc[key] = icd
                                    break
                    
    if current_proc:
        patient["Procedures"].append(current_proc)
        
    if patient["Procedures"]:
        results.append(patient)
        
    return results


async def extract_charge_data(document_type: str, text: str) -> dict:
    with open("C:/projects/Capstone/project_docs/New folder/capstone/debug_extraction.txt", "a", encoding="utf-8") as debug_f:
        debug_f.write(f"\n\n=== DOC TYPE: {document_type} ===\n{text}\n")
    
    doc_type_norm = document_type.lower().replace(" ", "_")
    text_upper = text.upper()
    
    # Try Recon Report first
    if doc_type_norm == "reconciliation_report" or "RECONCILIATION REPORT" in text_upper:
        res = heuristic_extract_recon_report(text)
        if res and any(p.get("Procedures") for p in res):
            return res
            
    # Try Encounter Superbill
    if "ENCOUNTER SUPERBILL" in text_upper:
        res = heuristic_extract_encounter_superbill(text)
        if res and any(p.get("Procedures") for p in res):
            return res
            
    # Try general Superbill
    if doc_type_norm in ["superbill", "charge_posting", "unknown"]:
        res = heuristic_extract_superbill(text)
        if res and any(p.get("Procedures") for p in res):
            return res
            
    # If it is face_sheet, or demographic_sheet, we strictly trust heuristics. Do not fall back to SLM for empty/totals pages.
    if doc_type_norm in ["face_sheet", "demographic_sheet"]:
        return []
            
    # Fallback to SLM
    settings = get_settings()
    url = settings.SLM_ENDPOINT if settings.SLM_ENDPOINT.endswith("/api/generate") else f"{settings.SLM_ENDPOINT.rstrip('/')}/api/generate"
    
    prompt = (
        "Extract charge posting data as a JSON array.\n"
        "CRITICAL INSTRUCTIONS:\n"
        "- Omit missing keys.\n"
        "- Do NOT invent data.\n"
        "- 'Procedure' = Valid CPT/HCPCS code. Prefer 'CPT' over generic 'procedure' texts.\n"
        "- 'Dx1', 'Dx2' = ICD codes. Extract separately.\n"
        "- 'ServFrom' = Service/Encounter date. Apply global dates to all patients.\n"
        "- 'Patient' = MRN/Chart No (numeric).\n"
        "- 'Patient Name' = First and Last name only.\n"
        "- Normalize dates to 'YYYY-MM-DD'.\n"
        "- Use 'reasoning' as scratchpad.\n\n"
        "--- EXAMPLE ---\n"
        "TEXT: PATIENT: 99887 Jane Doe DOCTOR: Dr. Smith DATE: 04/10/2022 CPT 99213 1 units $150.00 Dx J01.90\n\n"
        'OUTPUT: [{"reasoning": "Found patient ID 99887, name Jane Doe. Service date 04/10/2022. CPT 99213.", "Patient": "99887", "Patient Name": "Jane Doe", "Doctor": "Dr. Smith", "Procedures": [{"Procedure": "99213", "ServFrom": "2022-04-10", "Units": "1", "Amount": "150.00", "Dx1": "J01.90"}]}]\n'
        "--- END EXAMPLE ---\n\n"
        "OUTPUT FORMAT (STRICT JSON ARRAY):\n"
        "[\n"
        "  {\n"
        '    "reasoning": "string",\n'
        '    "Patient": "string",\n'
        '    "Patient Name": "string",\n'
        '    "Doctor": "string",\n'
        '    "Facility": "string",\n'
        '    "Refer Dr": "string",\n'
        '    "Procedures": [\n'
        "      {\n"
        '        "Procedure": "string",\n'
        '        "ServFrom": "YYYY-MM-DD",\n'
        '        "Thru": "YYYY-MM-DD",\n'
        '        "Units": "string",\n'
        '        "Amount": "string",\n'
        '        "Dx1": "string" // Expand to Dx2, Dx3... if needed\n'
        "      }\n"
        "    ]\n"
        "  }\n"
        "]\n\n"
        f"TEXT:\n{text}\n"
        "OUTPUT:\n"
    )

    async with httpx.AsyncClient(timeout=600.0) as client:
        payload = {
            "model": settings.SLM_MODEL_NAME,
            "prompt": prompt,
            "stream": False,
            "format": "json",
            "options": {
                "num_predict": 1000,
                "num_ctx": len(prompt) // 4 + 1000,
                "num_thread": 4,
                "temperature": 0.1
            }
        }
        try:
            response = await client.post(url, json=payload)
            response.raise_for_status()
            res_json = response.json()
            raw_output = res_json.get("response", "[]")
            try:
                import json
                parsed = json.loads(raw_output.strip())
                if isinstance(parsed, list):
                    # Filter out string elements that SLM might hallucinatively generate
                    parsed = [item for item in parsed if isinstance(item, dict)]
                    # Remove reasoning from output
                    for item in parsed:
                        item.pop("reasoning", None)
                    return parsed
                elif isinstance(parsed, dict):
                    parsed.pop("reasoning", None)
                    return [parsed]
                return []
            except ValueError:
                return []
        except Exception as e:
            import traceback
            print(f"SLM Extraction Exception: {str(e)}")
            traceback.print_exc()
            return []

async def extract_copay_log(text: str) -> dict:
    return {}

def heuristic_extract_eob(text: str) -> dict:
    text_upper = text.upper()
    payer_info = {}
    
    def safe_float(val: str) -> float:
        try:
            return float(val.replace(',', ''))
        except (ValueError, TypeError, AttributeError):
            return 0.0
            
    payer_match = re.search(r'(?:CARRIER|PAYER NAME)\s*:\s*(.+?)(?:\n|$)', text, re.IGNORECASE)
    if payer_match: payer_info["payer_name"] = payer_match.group(1).strip()
        
    check_match = re.search(r'(?:CHECK NUMBER|CHECK/EFT #)\s*:\s*(\d+)', text_upper)
    if check_match: payer_info["check_eft_number"] = check_match.group(1).strip()
        
    date_match = re.search(r'(?:PAYROLL\s+)?DATE\s*:\s*(\d{4}-\d{2}-\d{2}|\d{2}/\d{2}/\d{4})', text_upper)
    if date_match: payer_info["date"] = date_match.group(1).strip()
    
    # Defaults
    payer_info.setdefault("payer_address", "")
    payer_info.setdefault("payer_phone", "")
    payer_info.setdefault("provider_name", "")
    payer_info.setdefault("provider_number", "")
    payer_info.setdefault("provider_address", "")
    payer_info.setdefault("page", "")
        
    totals = {}
    total_payment = re.search(r'Total Payments Posted\s*:\s*([\d\.]+)', text)
    if total_payment: totals["check_amt"] = safe_float(total_payment.group(1).strip())
    total_adj = re.search(r'Total Adjustments Posted\s*:\s*([\d\.]+)', text)
    if total_adj: totals["other_adjustment_amt"] = safe_float(total_adj.group(1).strip())
    
    grand_totals = {}
    if totals: grand_totals = totals
        
    claims = []
    lines = text.split('\n')
    i = 0
    current_page = 1
    
    while i < len(lines):
        line = lines[i].strip()
        
        page_match = re.search(r'\[PAGE\s+(\d+)\]', line, re.IGNORECASE)
        if page_match:
            current_page = int(page_match.group(1))
            
        # Try different claim header formats
        # 1. 123456789 SMITH, JOHN
        m1 = re.match(r'^(\d{9,15})\s+([A-Z]+,\s*[A-Z]+)', line, re.IGNORECASE)
        # 2. OEB2995097302 GRISSOM, NANCY L 947684671 000738870039
        m2 = re.match(r'^([A-Z0-9]{10,20})\s+([A-Z]+,\s*[A-Z]+(?:\s+[A-Z])?)\s+\d+\s+\d+', line, re.IGNORECASE)
        # 3. BOYER, ROBERT W HIC 981639147 ACTN 000515770070 ICN BHM6753228100
        m3 = re.match(r'^([A-Z]+,\s*[A-Z]+(?:\s+[A-Z])?)\s+HIC\s+.*ICN\s+([A-Z0-9]+)', line, re.IGNORECASE)
        # 4. BNA6501318700 HILL, JANE L 997865684 001014690010
        m4 = re.match(r'^([A-Z0-9]{10,20})\s+([A-Z]+,\s*[A-Z]+(?:\s+[A-Z])?)\s+\d+', line, re.IGNORECASE)

        claim_num = None
        patient = None

        if m1:
            claim_num, patient = m1.group(1), m1.group(2)
        elif m2:
            claim_num, patient = m2.group(1), m2.group(2)
        elif m3:
            patient, claim_num = m3.group(1), m3.group(2)
        elif m4:
            claim_num, patient = m4.group(1), m4.group(2)

        if claim_num and patient:
            claim = {
                "claim_number": claim_num.strip(),
                "patient_name": patient.strip(),
                "original_contract_number": "",
                "corrected_contract_number": "",
                "patient_control_number": "",
                "Page": current_page,
                "DETAILS": [],
                "CLAIM_TOTALS": {}
            }
            j = i + 1
            while j < min(i + 15, len(lines)):
                dline = lines[j].strip()
                if re.match(r'^(\d{9,15}|[A-Z0-9]{10,20})\s+[A-Z]+,', dline, re.IGNORECASE) or \
                   re.match(r'^([A-Z]+,\s*[A-Z]+(?:\s+[A-Z])?)\s+HIC\s+', dline, re.IGNORECASE):
                    break
                detail_match = re.match(r'^(\d{6}|\d{2}/\d{2}/\d{4})\s+(\d{6}|\d{2}/\d{2}/\d{4})', dline)
                if detail_match:
                    parts = dline.split()
                    if len(parts) >= 5:
                        payment = parts[-1]
                        adj = parts[-2]
                        writeoff = parts[-3]
                        if re.match(r'^\d+$', parts[-4]) and not '.' in parts[-4]:
                            contr = parts[-4]
                            resp = parts[-5]
                            pt_idx = -6
                        else:
                            contr = ''
                            resp = parts[-4]
                            pt_idx = -5
                        
                        if (len(parts) + pt_idx) > 4:
                            ptcode = parts[5]
                        else:
                            ptcode = ''
                        
                        date_from = normalize_date(parts[0])[0] or parts[0]
                        date_thru = normalize_date(parts[1])[0] or parts[1]
                        
                        claim["DETAILS"].append({
                            "dates_of_service_from": date_from,
                            "dates_of_service_thru": date_thru,
                            "orig_pot": parts[2] if len(parts) > 2 else "",
                            "orig_procedures_codes": parts[3] if len(parts) > 3 else "",
                            "total_charged": safe_float(parts[4] if len(parts) > 4 else ""),
                            "patient_resp_codes": ptcode,
                            "patient_resp_amt": safe_float(resp),
                            "contractual_or_writeoff_codes": contr,
                            "contractual_or_writeoff_amount": safe_float(writeoff),
                            "other_adjustments_codes": "",
                            "other_adjustments_amount": safe_float(adj),
                            "payment": safe_float(payment)
                        })
                    elif len(parts) == 3:
                        proc = lines[j+1].strip() if j+1 < len(lines) else ""
                        charges = lines[j+2].strip() if j+2 < len(lines) else ""
                        date_from = normalize_date(parts[0])[0] or parts[0]
                        date_thru = normalize_date(parts[1])[0] or parts[1]
                        
                        claim["DETAILS"].append({
                            "dates_of_service_from": date_from,
                            "dates_of_service_thru": date_thru,
                            "orig_pot": "",
                            "orig_procedures_codes": proc,
                            "total_charged": safe_float(charges),
                            "patient_resp_codes": "",
                            "patient_resp_amt": 0.0,
                            "contractual_or_writeoff_codes": "",
                            "contractual_or_writeoff_amount": 0.0,
                            "other_adjustments_codes": "",
                            "other_adjustments_amount": 0.0,
                            "payment": 0.0
                        })
                j += 1
            claims.append(claim)
        i += 1
        
    if claims:
        return {"payer_info": payer_info, "claims": claims, "grand_totals": grand_totals, "code_legend": {}}
    return None

async def extract_eob_data(text: str) -> dict:
    with open("C:/projects/Capstone/project_docs/New folder/capstone/debug_eob_extraction.txt", "a", encoding="utf-8") as debug_f:
        debug_f.write(f"\n\n=== EOB TEXT ===\n{text}\n")
        
    # Try heuristic fast-path first to bypass SLM completely
    heuristic_res = heuristic_extract_eob(text)
    if heuristic_res:
        return heuristic_res
        
    settings = get_settings()
    url = settings.SLM_ENDPOINT if settings.SLM_ENDPOINT.endswith("/api/generate") else f"{settings.SLM_ENDPOINT.rstrip('/')}/api/generate"
    
    prompt = (
        "Extract the Explanation of Benefits (EOB) / Payment data as a JSON object matching this exact structure.\n"
        "CRITICAL INSTRUCTIONS:\n"
        "- Do NOT output the word 'string'. Replace with actual values from the text.\n"
        "- If a value is not found, omit the key entirely to save space.\n"
        "- Extract ONLY the claims explicitly present in the text. Do not invent or hallucinate data.\n"
        "- 'CPT' or 'CPT code' refers ONLY to 'PROCEDURE CODE' and nothing else.\n"
        "- 'Order of diagnosis code' or 'ICD code' refers to 'Dx1', 'Dx2', etc., in order. If there is an ICD code, use it and SKIP the diagnosis code entirely. If they are separated by commas (e.g. Z00.00, N40.1), extract them as separate fields.\n"
        "- 'FROM' is the entry/service date. Apply global dates to all patients if present.\n"
        "- 'PATIENT' MUST contain ONLY the patient's actual name. Do not include phone numbers, addresses, etc.\n"
        "- Normalize all dates to 'YYYY-MM-DD'.\n"
        "- The text contains multiple pages separated by [PAGE X] headers. Output the 'Page' integer indicating the page number.\n"
        "- Use the 'reasoning' field in each claim as a scratchpad.\n\n"
        "--- EXAMPLE ---\n"
        "TEXT:\n[PAGE 1]\nPAYER: Aetna\nCHECK: 123456 DATE: 04/10/2022\n123456789 SMITH, JOHN\n04/01/22 04/01/22 99213 150.00 0.00 50.00 100.00\n\n"
        'OUTPUT: {"payer_info": {"payer name": "Aetna", "CHECK/EFT #": "123456", "DATE": "2022-04-10"}, "claims": [{"reasoning": "Claim on PAGE 1.", "CLAIM NUMBER": "123456789", "PATIENT": "SMITH, JOHN", "Page": 1, "DETAILS": [{"FROM": "2022-04-01", "THRU": "2022-04-01", "PROCEDURE CODE": "99213", "CHARGES": "150.00"}]}]}\n'
        "--- END EXAMPLE ---\n\n"
        "OUTPUT FORMAT (STRICT JSON OBJECT):\n"
        "{\n"
        '    "payer_info": {\n'
        '        "payer name": "string",\n'
        '        "payer address": "string",\n'
        '        "phone": "string",\n'
        '        "client name": "string",\n'
        '        "PROVIDER #": "string",\n'
        '        "client address": "string",\n'
        '        "DATE": "YYYY-MM-DD",\n'
        '        "CHECK/EFT #": "string",\n'
        '        "TOTALS": {\n'
        '            "# OF CLAIMS": "string",\n'
        '            "BILLED AMOUNT": "string",\n'
        '            "PATIENT AMOUNT": "string",\n'
        '            "CONTRACT AMOUNT": "string",\n'
        '            "OTHER ADJUSTMENT AMOUNT": "string",\n'
        '            "CHECK AMOUNT": "string"\n'
        '        }\n'
        '    },\n'
        '    "claims": [\n'
        '        {\n'
        '            "reasoning": "string",\n'
        '            "CLAIM NUMBER": "string",\n'
        '            "PATIENT": "string",\n'
        '            "ORIGINAL CONTRACT": "string",\n'
        '            "CORRECTED CONTRACT": "string",\n'
        '            "PATIENT CONTROL NUMBER": "string",\n'
        '            "DETAILS": [\n'
        '                {\n'
        '                    "FROM": "MM-DD-YYYY",\n'
        '                    "THRU": "MM-DD-YYYY",\n'
        '                    "POT": "string",\n'
        '                    "PROCEDURE CODE": "string",\n'
        '                    "CHARGES": "string",\n'
        '                    "PATIENT CODES": "string",\n'
        '                    "RESPONSIBILITY AMT": "string",\n'
        '                    "CONTRACTUAL CODES": "string",\n'
        '                    "WRITE OFF AMOUNT": "string",\n'
        '                    "ADJUSTMENTS AMOUNTS": "string",\n'
        '                    "PAYMENTS": "string",\n'
        '                    "OTHER CODES": "string"\n'
        '                }\n'
        '            ],\n'
        '            "CLAIM TOTALS": {\n'
        '                "TOTAL CHARGES": "string",\n'
        '                "TOTAL RESPONSIBILITY AMT": "string",\n'
        '                "TOTAL WRITE OFF AMOUNT": "string",\n'
        '                "TOTAL ADJUSTMENTS AMOUNTS": "string",\n'
        '                "TOTAL PAYMENT": "string"\n'
        '            },\n'
        '            "Page": int \n'
        '        }\n'
        '    ]\n'
        "}\n\n"
        f"TEXT:\n{text}\n"
        "OUTPUT:\n"
    )

    async with httpx.AsyncClient(timeout=600.0) as client:
        payload = {
            "model": settings.SLM_MODEL_NAME,
            "prompt": prompt,
            "stream": False,
            "format": "json",
            "options": {
                "num_predict": 600,
                "num_ctx": len(prompt) // 4 + 1000,
                "num_thread": 4,
                "temperature": 0.1
            }
        }
        try:
            response = await client.post(url, json=payload)
            response.raise_for_status()
            res_json = response.json()
            raw_output = res_json.get("response", "{}")
            try:
                import json
                parsed = json.loads(raw_output.strip())
                if isinstance(parsed, dict):
                    parsed.pop("reasoning", None)
                    if "claims" in parsed and isinstance(parsed["claims"], list):
                        for c in parsed["claims"]:
                            if isinstance(c, dict): c.pop("reasoning", None)
                    return parsed
                return {}
            except ValueError:
                return {}
        except Exception as e:
            import traceback
            print(f"SLM EOB Extraction Exception: {str(e)}")
            traceback.print_exc()
            return {}

async def extract_unknown_data(text: str) -> dict:
    """Uses the SLM to extract generic details like names, amounts, credits from unknown documents."""
    settings = get_settings()
    url = settings.SLM_ENDPOINT if settings.SLM_ENDPOINT.endswith("/api/generate") else f"{settings.SLM_ENDPOINT.rstrip('/')}/api/generate"
    
    prompt = (
        "You are a highly accurate data extraction assistant for medical billing.\n"
        "Your task is to extract medical billing, claim, and payment data from the text, similar to an EOB, face sheet, or superbill.\n"
        "Extract ONLY data related to patients, claims, dates of service, procedure codes, billed amounts, payments, adjustments, and provider details.\n"
        "CRITICAL INSTRUCTIONS:\n"
        "- IGNORE all general text, correspondence, disclaimers, policy explanations, headers, and footers.\n"
        "- Do NOT output placeholders or empty examples. Extract ACTUAL values from the text.\n"
        "- HALLUCINATION IS STRICTLY FORBIDDEN. Do NOT invent, guess, or infer any names, codes, or dates. If a field is not explicitly present in the text, you MUST omit it or leave it empty.\n"
        "- The text contains multiple pages separated by [PAGE X] headers. For every extracted object or array item, you MUST include a 'page_number' integer field indicating which page it was found on.\n"
        "- IMPORTANT: If a single page contains multiple patients, you MUST create a separate object in the 'extracted_data' array for EACH patient.\n"
        "- Format the output EXACTLY matching the following JSON structure. If a field is not found, leave it as an empty string or omit it. Do NOT make up keys.\n"
        "- Use the 'reasoning' field as a scratchpad.\n\n"
        "--- EXAMPLE ---\n"
        "TEXT:\n[PAGE 1]\nPatient: Mario Rivera DOB: 01/01/1980\nService 12/04/23 Code: 99213 Amount: $150.00\n\n"
        'OUTPUT: {"extracted_data": [{"reasoning": "Mario Rivera on PAGE 1. Service 2023-12-04, CPT 99213.", "Patient Name": "Mario Rivera", "Procedures": [{"Procedure": "99213", "ServFrom": "2023-12-04", "Amount": "150.00"}], "page_number": 1}]}\n'
        "--- END EXAMPLE ---\n\n"
        "OUTPUT FORMAT (STRICT JSON OBJECT):\n"
        "{\n"
        '  "extracted_data": [\n'
        '    {\n'
        '      "reasoning": "string",\n'
        '      "Patient Name": "string",\n'
        '      "Patient ID": "string",\n'
        '      "Doctor": "string",\n'
        '      "Facility": "string",\n'
        '      "Refer Dr": "string",\n'
        '      "Procedures": [\n'
        '        {\n'
        '          "Procedure": "string",\n'
        '          "ServFrom": "YYYY-MM-DD",\n'
        '          "Thru": "YYYY-MM-DD",\n'
        '          "Units": "string",\n'
        '          "Amount": "string",\n'
        '          "Dx1": "string"\n'
        '        }\n'
        '      ],\n'
        '      "page_number": int\n'
        '    }\n'
        '  ]\n'
        "}\n\n"
        "- If you do not find any patient, claim, or payment data in this text, simply return an empty object {}.\n\n"
        f"TEXT:\n{text}"
    )
    
    async with httpx.AsyncClient(timeout=600.0) as client:
        payload = {
            "model": settings.SLM_MODEL_NAME,
            "prompt": prompt,
            "stream": False,
            "format": "json",
            "options": {
                "num_predict": 4000,
                "num_ctx": len(prompt) // 4 + 2000,
                "num_thread": 4,
                "temperature": 0.1
            }
        }
        
        try:
            response = await client.post(url, json=payload)
            response.raise_for_status()
            res_json = response.json()
            raw_output = res_json.get("response", "{}")
            try:
                import json
                clean_output = raw_output.replace("```json", "").replace("```", "").strip()
                parsed = json.loads(clean_output)
                if isinstance(parsed, dict):
                    parsed.pop("reasoning", None)
                    if "extracted_data" in parsed and isinstance(parsed["extracted_data"], list):
                        for c in parsed["extracted_data"]:
                            if isinstance(c, dict): c.pop("reasoning", None)
                    return parsed
                if isinstance(parsed, list):
                    for c in parsed:
                        if isinstance(c, dict): c.pop("reasoning", None)
                    return {"extracted_data": parsed}
                return {}
            except ValueError:
                return {}
        except Exception as e:
            import traceback
            print(f"SLM Unknown Extraction Exception: {str(e)}")
            traceback.print_exc()
            return {}
