import json
import requests
from typing import Dict, List, Any
from app.config import get_settings


def _clean_json_response(response: str) -> str:
    """Clean markdown code fences from JSON response."""
    response = response.strip()
    
    # Remove opening fence (```json or ```)
    if response.startswith('```json'):
        response = response[7:]  # Remove ```json
    elif response.startswith('```'):
        response = response[3:]   # Remove ```
    
    # Remove closing fence (```)
    if response.endswith('```'):
        response = response[:-3]
    
    return response.strip()


def _send_to_ollama(model_name: str, prompt: str) -> str:
    """Send prompt to Ollama and return the response."""
    settings = get_settings()
    endpoint = settings.SLM_ENDPOINT
    
    try:
        response = requests.post(endpoint, json={
            "model": model_name,
            "prompt": prompt,
            "stream": False
        }, timeout=60)
        
        if response.status_code == 200:
            result = response.json()
            return result.get("response", "")
        else:
            print(f"❌ Ollama request failed with status {response.status_code}: {response.text}")
            return ""
    except Exception as e:
        print(f"❌ Error calling Ollama: {str(e)}")
        return ""


def extract_document(document_type: str, text: str) -> Dict[str, Any]:
    """Extract structured fields from document text using Ollama."""
    
    settings = get_settings()
    model_name = settings.SLM_MODEL_NAME or "phi4-mini"
    
    # Build document-specific extraction prompt
    if document_type == "claim_form":
        system_prompt = "You are an expert at extracting structured data from insurance claim forms. Extract the following fields and respond with only valid JSON using the exact field names provided. Use empty string \"\" for any field not found, never omit fields or guess values."
        
        user_prompt = f"""Extract fields from this insurance claim form text. Required JSON structure:
{{
    "claimId": "",
    "patient": {{
        "patientId": "",
        "name": "",
        "age": "",
        "gender": "",
        "phone": "",
        "address": ""
    }},
    "nominee": {{
        "name": "",
        "relationship": "",
        "age": "",
        "phone": "",
        "address": ""
    }},
    "policy": {{
        "policyNumber": "",
        "provider": "",
        "policyType": ""
    }},
    "hospital": {{
        "hospitalName": "",
        "doctorName": "",
        "admissionDate": "",
        "dischargeDate": ""
    }},
    "diagnosis": {{
        "primaryDiagnosis": "",
        "secondaryDiagnosis": ""
    }},
    "billing": {{
        "billAmount": "",
        "claimAmount": ""
    }}
}}

Text to extract from:
{text}"""

    elif document_type == "bill":
        system_prompt = "You are an expert at extracting billing information from medical bills. Extract the following fields and respond with only valid JSON using the exact field names provided."
        
        user_prompt = f"""Extract billing information from this medical bill text. Required JSON structure:
{{
    "itemizedCharges": [
        {{"description": "", "amount": ""}}
    ],
    "billAmount": ""
}}

Text to extract from:
{text}"""

    elif document_type == "discharge_summary":
        system_prompt = "You are an expert at extracting information from hospital discharge summaries. Extract the following fields and respond with only valid JSON using the exact field names provided."
        
        user_prompt = f"""Extract discharge summary information from this text. Required JSON structure:
{{
    "treatment": {{
        "treatmentGiven": "",
        "conditionAtDischarge": "",
        "dischargingPhysician": ""
    }},
    "diagnosis": {{
        "primaryDiagnosis": "",
        "secondaryDiagnosis": ""
    }}
}}

Text to extract from:
{text}"""

    elif document_type == "prescription":
        system_prompt = "You are an expert at extracting prescription medication information. Extract the following fields and respond with only valid JSON using the exact field names provided."
        
        user_prompt = f"""Extract prescription medication information from this text. Required JSON structure:
{{
    "medications": [
        {{"name": "", "dosage": "", "frequency": "", "duration": ""}}
    ]
}}

Text to extract from:
{text}"""

    elif document_type == "medical_report":
        system_prompt = "You are an expert at extracting information from medical test reports. Extract the following fields and respond with only valid JSON using the exact field names provided."
        
        user_prompt = f"""Extract medical test results and impression from this report text. Required JSON structure:
{{
    "testResults": [
        {{"testName": "", "result": "", "referenceRange": ""}}
    ],
    "impression": ""
}}

Text to extract from:
{text}"""

    else:
        return {"error": f"Unknown document type: {document_type}"}

    # Combine system and user prompts
    full_prompt = f"{system_prompt}\n\n{user_prompt}"

    # Debug information before generation
    print(f"\n=== EXTRACTION DEBUG ===")
    print(f"Document type: {document_type}")
    print(f"Text to extract from (first 200 chars): {text[:200]}...")
    print(f"Model: {model_name}")
    print(f"Endpoint: {settings.SLM_ENDPOINT}")

    try:
        # Send to Ollama
        response = _send_to_ollama(model_name, full_prompt)
        
        if not response:
            return {"error": "No response from Ollama"}
        
        # Debug information after generation
        print(f"Raw model response (first 500 chars): {response[:500]}...")
        print(f"Raw model response (full): {repr(response)}")
        
        # Try to parse JSON response
        try:
            extracted_data = json.loads(_clean_json_response(response))
            print(f"✅ JSON parsing SUCCESS for {document_type}")
            print(f"Extracted data keys: {list(extracted_data.keys()) if isinstance(extracted_data, dict) else 'Not a dict'}")
            return extracted_data
        except json.JSONDecodeError as e:
            print(f"❌ JSON parsing FAILED for {document_type}: {str(e)}")
            print(f"Attempting retry with stricter prompt...")
            
            # Retry with stricter instruction
            retry_prompt = f"{system_prompt} Respond with ONLY the JSON object, no additional text, comments, or formatting.\n\n{user_prompt}"
            
            retry_response = _send_to_ollama(model_name, retry_prompt)
            
            if not retry_response:
                return {"error": "No response from Ollama on retry"}
            
            print(f"Retry response: {repr(retry_response)}")
            
            try:
                extracted_data = json.loads(_clean_json_response(retry_response))
                print(f"✅ JSON parsing SUCCESS on retry for {document_type}")
                return extracted_data
            except json.JSONDecodeError as e2:
                print(f"❌ JSON parsing FAILED on retry for {document_type}: {str(e2)}")
                return {"error": "Failed to parse JSON response after retry"}
            
    except Exception as e:
        print(f"❌ EXCEPTION in extract_document for {document_type}: {str(e)}")
        print(f"Exception type: {type(e).__name__}")
        return {"error": f"Extraction failed: {str(e)}"}

def score_field_evidence(extracted_fields: Dict[str, Any], source_text: str) -> Dict[str, float]:
    """Score the evidence for each extracted field against the source text."""
    scores = {}
    source_lower = source_text.lower()
    
    def check_field_evidence(field_name: str, field_value: Any) -> float:
        """Check how well a field value is supported by the source text."""
        if isinstance(field_value, str) and field_value.strip():
            # Check if the extracted value appears in source text
            value_lower = field_value.lower().strip()
            if value_lower in source_lower:
                return 1.0
            # Check for partial matches (>70% similarity for names, dates, etc.)
            words = value_lower.split()
            if len(words) > 1:
                matches = sum(1 for word in words if len(word) > 2 and word in source_lower)
                return matches / len(words) if words else 0.0
            return 0.5 if len(value_lower) > 3 else 0.0
        return 0.0
    
    def process_object(obj: Dict[str, Any], prefix: str = ""):
        """Recursively process nested objects and arrays."""
        for key, value in obj.items():
            field_path = f"{prefix}.{key}" if prefix else key
            
            if isinstance(value, dict):
                process_object(value, field_path)
            elif isinstance(value, list):
                for i, item in enumerate(value):
                    if isinstance(item, dict):
                        process_object(item, f"{field_path}[{i}]")
                    else:
                        scores[f"{field_path}[{i}]"] = check_field_evidence(f"{field_path}[{i}]", item)
            else:
                scores[field_path] = check_field_evidence(field_path, value)
    
    process_object(extracted_fields)
    
    # Calculate overall score
    non_empty_scores = [score for score in scores.values() if score > 0]
    overall_score = sum(non_empty_scores) / len(non_empty_scores) if non_empty_scores else 0.0
    
    scores["overallScore"] = overall_score
    return scores

def merge_patient_extraction(patient_documents: List[Dict[str, Any]]) -> tuple[Dict[str, Any], int, int]:
    """
    Merge extraction results from multiple documents for a single patient.
    
    Returns:
        tuple: (merged_claim, extraction_count, empty_count)
    """
    merged_claim = {
        "patient": {"patientId": "", "name": "", "age": "", "gender": "", "phone": "", "address": ""},
        "nominee": {"name": "", "relationship": "", "age": "", "phone": "", "address": ""},
        "policy": {"policyNumber": "", "provider": "", "policyType": ""},
        "hospital": {"hospitalName": "", "doctorName": "", "admissionDate": "", "dischargeDate": ""},
        "diagnosis": {"primaryDiagnosis": "", "secondaryDiagnosis": ""},
        "billing": {"billAmount": "", "claimAmount": "", "itemizedCharges": []},
        "treatment": {"treatmentGiven": "", "conditionAtDischarge": "", "dischargingPhysician": ""},
        "medications": [],
        "testResults": [],
        "impression": "",
        "validation": {"fieldScores": {}, "overallScore": 0.0}
    }
    
    all_field_scores = {}
    extraction_count = 0
    empty_count = 0
    
    for doc in patient_documents:
        doc_type = doc.get("document_type", "unknown")
        doc_text = doc.get("text", "")
        
        # Extract fields from this document
        extracted = extract_document(doc_type, doc_text)
        
        if "error" not in extracted:
            # Score the extracted fields
            scores = score_field_evidence(extracted, doc_text)
            
            # Merge extracted data into merged_claim
            def merge_fields(source: Dict, target: Dict, prefix: str = ""):
                nonlocal extraction_count, empty_count
                
                for key, value in source.items():
                    if key == "error":
                        continue
                        
                    if isinstance(value, dict) and key in target:
                        if isinstance(target[key], dict):
                            merge_fields(value, target[key], prefix + "." + key if prefix else key)
                    elif isinstance(value, list):
                        if key in target and isinstance(target[key], list):
                            target[key].extend(value)
                            if value:  # Only count if list has items
                                extraction_count += len(value)
                    elif isinstance(value, str) and value.strip():
                        if key in target and not target[key].strip():
                            target[key] = value
                            extraction_count += 1
                        elif key not in target:
                            target[key] = value
                            extraction_count += 1
                    else:
                        empty_count += 1
            
            merge_fields(extracted, merged_claim)
            
            # Collect field scores
            for field_name, score in scores.items():
                if field_name != "overallScore":
                    all_field_scores[field_name] = max(all_field_scores.get(field_name, 0.0), score)
    
    # Calculate final validation scores
    merged_claim["validation"]["fieldScores"] = all_field_scores
    non_empty_scores = [score for score in all_field_scores.values() if score > 0]
    merged_claim["validation"]["overallScore"] = sum(non_empty_scores) / len(non_empty_scores) if non_empty_scores else 0.0
    
    return merged_claim, extraction_count, empty_count