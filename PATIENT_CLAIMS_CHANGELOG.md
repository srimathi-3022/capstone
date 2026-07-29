# Multi-Patient Claims Processing Implementation

## Overview
Modified the claims processing system to create separate claim IDs for each distinct patient found in uploaded documents, instead of creating one claim ID per PDF upload.

## Changes Made

### Modified: `app/routes/claims.py`

#### Before:
- One PDF upload = one claim ID regardless of patient count
- Patient grouping was performed but all documents stored under single claim
- Response included patient groups but single claim ID

#### After:
- One PDF upload = separate claim ID for each distinct patient
- Individual claim records created for each patient group  
- Patient-specific OCR text stored with each claim
- Enhanced response with multiple claim IDs

### Key Implementation Details

1. **Patient Claim Creation**
   - After patient grouping, iterate through each patient group
   - Generate unique claim ID for each patient: `CLM-YYYYMMDD-XXXXXX`
   - Extract and combine OCR text for patient's documents only
   - Create separate `Claim` record in database for each patient
   - Add audit log entry for each patient claim creation

2. **Unmatched Documents Handling**
   - Documents that cannot be matched to any patient remain in original claim
   - If no unmatched documents exist, original claim is deleted
   - If no patients found at all, original claim retains all text

3. **Enhanced Response Format**
   ```json
   {
     "job_id": "...",
     "original_claim_id": "CLM-...",
     "status": "Processing",
     "files_received": 1,
     "quality_check": [...],
     "patient_claims": [
       {
         "claim_id": "CLM-20241201-ABC123",
         "patient_key": "POL123",
         "patient_name": "John Smith", 
         "documents_count": 2,
         "document_types": ["claim_form", "bill"]
       }
     ],
     "unmatched_documents": 1,
     "total_patients_found": 2
   }
   ```

4. **Audit Trail Enhancement**
   - Added `PATIENT_CLAIM_CREATED` audit log action
   - Logs patient name, key, and document count for each created claim
   - Maintains existing audit logs for quality check, OCR, classification, etc.

## Testing
- Verified syntax and import functionality
- Tested patient grouping with multi-patient scenarios
- Validated claim creation logic with mock data
- Confirmed handling of unmatched documents

## Database Impact
- Multiple claim records now created per upload (one per patient)
- Each claim contains only that patient's document text
- Original claim ID may be deleted if all documents matched to patients
- Audit log entries reference appropriate claim IDs

## API Compatibility
- Response format changed to include `patient_claims` array
- `claim_id` field replaced with `original_claim_id` 
- Added new fields: `patient_claims`, `unmatched_documents`, `total_patients_found`
- Clients should be updated to handle multiple claim IDs per upload

## Benefits
1. **Better Organization**: Each patient has isolated claim record
2. **Improved Processing**: Patient-specific text improves downstream processing
3. **Enhanced Tracking**: Individual claim IDs enable better claim lifecycle management
4. **Audit Clarity**: Clear audit trail for each patient's claim creation
5. **Scalability**: System naturally handles any number of patients per upload