
import os
import uuid
import asyncio
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from app.auth import admin_or_operator, any_role
from app.config import settings
from app.db import get_claims_collection, get_audit_collection
from app.models.claim import Claim, PROCESSING, COMPLETED, UNDER_REVIEW
from app.models.audit_log import AuditLog
from app.pipeline.quality_check import check_quality
from app.pipeline.preprocessing import preprocess
from app.pipeline.ocr import run_ocr, PAGE_SEPARATOR
from app.pipeline.normalization import normalize_text
from app.pipeline.classification import classify_documents, group_by_patient
from app.pipeline.extraction import merge_patient_extraction
from app.pipeline.validation import validate_claim
import traceback


router = APIRouter(prefix="/api/claims")

MAX_FILE_SIZE = settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024


@router.post("/upload")
async def upload_claims(
    files: list[UploadFile] = File(...),
    user: dict = Depends(admin_or_operator),
):
    for f in files:
        if f.content_type != "application/pdf":
            raise HTTPException(
                status_code=400,
                detail=f"Only PDF files are accepted. Got '{f.content_type}' for '{f.filename}'",
            )

    file_bytes_list = []
    for f in files:
        content = await f.read()
        if len(content) > MAX_FILE_SIZE:
            raise HTTPException(
                status_code=413,
                detail=f"File '{f.filename}' exceeds {settings.MAX_UPLOAD_SIZE_MB}MB limit",
            )
        file_bytes_list.append((f.filename, content))

    job_id = str(uuid.uuid4())
    claim_id = f"CLM-{datetime.now(timezone.utc).strftime('%Y%m%d')}-{uuid.uuid4().hex[:6]}"
    temp_dir = os.path.join(settings.TEMP_DIR, job_id)
    os.makedirs(temp_dir, exist_ok=True)

    saved_files = []
    for filename, content in file_bytes_list:
        filepath = os.path.join(temp_dir, filename or "upload.pdf")
        with open(filepath, "wb") as out:
            out.write(content)
        saved_files.append(filepath)

    now = datetime.now(timezone.utc).isoformat()

    claim = Claim(
        claimId=claim_id,
        processingStatus=PROCESSING,
        uploadedBy=user["sub"],
        createdAt=now,
        updatedAt=now,
    )
    claims_col = get_claims_collection()
    await claims_col.insert_one(claim.model_dump())

    # audit = AuditLog(
    #     claimId=claim_id,
    #     action="upload_complete",
    #     actorType="USER",
    #     performedBy=user["sub"],
    #     timestamp=now,
    #     remarks=f"{len(files)} file(s) received",
    # )
    audit_col = get_audit_collection()
    # await audit_col.insert_one(audit.model_dump())

    # run quality check on each saved PDF
    quality_results = []
    all_extracted_text = []
    
    try:
        for filepath in saved_files:
            result = check_quality(filepath)
            quality_results.append(result)

            # quality_audit = AuditLog(
            #     claimId=claim_id,
            #     action="QUALITY_CHECK",
            #     actorType="SYSTEM",
            #     performedBy="system",
            #     timestamp=datetime.now(timezone.utc).isoformat(),
            #     remarks=f"Pages: {result['total_pages']}, Overall: {result['quality']}, Issues: {result['issues']}, Page details: " + str([f"P{p['page']}:{p['quality']}" for p in result['pages']]),
            # )
            # await audit_col.insert_one(quality_audit.model_dump())

            if result["quality"] == "poor":
                processed_path, before_q, after_q = preprocess(filepath, result["issues"])
                # preprocess_audit = AuditLog(
                #     claimId=claim_id,
                #     action="PREPROCESSING_APPLIED",
                #     actorType="SYSTEM",
                #     performedBy="system",
                #     timestamp=datetime.now(timezone.utc).isoformat(),
                #     remarks=f"Fixes applied: {result['issues']}, BEFORE: pages={before_q['total_pages']} quality={before_q['quality']}, AFTER: pages={after_q['total_pages']} quality={after_q['quality']}, issues_remaining: {after_q['issues']}",
                # )
                # await audit_col.insert_one(preprocess_audit.model_dump())
                final_path = processed_path
            else:
                final_path = filepath

            # Run OCR on the processed file
            try:
                extracted_text = run_ocr(final_path)
                
                # Normalize the extracted text
                normalized_text = normalize_text(extracted_text)
                
                # # Log normalization
                # norm_audit = AuditLog(
                #     claimId=claim_id,
                #     action="NORMALIZATION_DONE",
                #     actorType="SYSTEM", 
                #     performedBy="system",
                #     timestamp=datetime.now(timezone.utc).isoformat(),
                #     remarks=f"BEFORE: {extracted_text[:100]}... | AFTER: {normalized_text[:100]}..."
                # )
                # await audit_col.insert_one(norm_audit.model_dump())
                

                
                # Use normalized_text instead of extracted_text for storage
                all_extracted_text.append(normalized_text)
                
                # Count pages for audit
                import fitz
                pdf_doc = fitz.open(final_path)
                page_count = len(pdf_doc)
                pdf_doc.close()
                
                # Log successful OCR
                # ocr_audit = AuditLog(
                #     claimId=claim_id,
                #     action="OCR_COMPLETED",
                #     actorType="SYSTEM",
                #     performedBy="system",
                #     timestamp=datetime.now(timezone.utc).isoformat(),
                #     remarks=f"OCR completed for {page_count} pages, text preview: {normalized_text[:100]}..."
                # )
                # await audit_col.insert_one(ocr_audit.model_dump())
                
            except Exception as ocr_error:
                # Log OCR failure but don't fail the entire pipeline
                # ocr_fail_audit = AuditLog(
                #     claimId=claim_id,
                #     action="OCR_FAILED",
                #     actorType="SYSTEM",
                #     performedBy="system",
                #     timestamp=datetime.now(timezone.utc).isoformat(),
                #     remarks=f"OCR failed: {str(ocr_error)}"
                # )
                # await audit_col.insert_one(ocr_fail_audit.model_dump())
                all_extracted_text.append("")  # Add empty text for failed OCR

        # Update claim with OCR text
        combined_ocr_text = f"\n\n{PAGE_SEPARATOR}\n\n".join(all_extracted_text)
        
        # Classify all documents from combined text
        if combined_ocr_text.strip():
            classified_docs = classify_documents(combined_ocr_text)
            
            # Log classification for all documents
            doc_types = [doc["document_type"] for doc in classified_docs]
            doc_type_summary = ", ".join([f"{doc_type}({doc_types.count(doc_type)})" 
                                         for doc_type in set(doc_types)])
            
            # classification_audit = AuditLog(
            #     claimId=claim_id,
            #     action="CLASSIFICATION_DONE",
            #     actorType="SYSTEM",
            #     performedBy="system", 
            #     timestamp=datetime.now(timezone.utc).isoformat(),
            #     remarks=f"Found {len(classified_docs)} documents: {doc_type_summary}"
            # )
            # await audit_col.insert_one(classification_audit.model_dump())
            
            # Group documents by patient
            patient_groups = group_by_patient(classified_docs)
            
            # Log patient grouping
            patient_count = len(patient_groups["patients"])
            unmatched_count = len(patient_groups["unmatched"])
            
            # grouping_audit = AuditLog(
            #     claimId=claim_id,
            #     action="PATIENT_GROUPING_DONE",
            #     actorType="SYSTEM",
            #     performedBy="system",
            #     timestamp=datetime.now(timezone.utc).isoformat(),
            #     remarks=f"Found {patient_count} distinct patients, {unmatched_count} unmatched documents"
            # )
            # await audit_col.insert_one(grouping_audit.model_dump())

            # Create separate claims for each patient
            created_claims = []
            
            for patient_group in patient_groups["patients"]:
                # Generate unique claim ID for this patient
                patient_claim_id = f"CLM-{datetime.now(timezone.utc).strftime('%Y%m%d')}-{uuid.uuid4().hex[:6]}"
                
                # Extract patient documents text
                patient_documents_text = []
                for doc in patient_group["documents"]:
                    patient_documents_text.append(doc["text"])
                
                patient_combined_text = f"\n\n{PAGE_SEPARATOR}\n\n".join(patient_documents_text)
                
                # Create claim record for this patient
                patient_claim = Claim(
                    claimId=patient_claim_id,
                    processingStatus=PROCESSING,
                    uploadedBy=user["sub"],
                    ocrText=patient_combined_text,
                    createdAt=now,
                    updatedAt=now,
                )
                
                # Save patient claim to database
                await claims_col.insert_one(patient_claim.model_dump())
                
                # Log patient claim creation
                patient_claim_audit = AuditLog(
                    claimId=patient_claim_id,
                    action="PATIENT_CLAIM_CREATED",
                    actorType="SYSTEM",
                    performedBy="system",
                    timestamp=now,
                    remarks=f"Created claim for patient: {patient_group['patient_name']}, key: {patient_group['patient_key']}, documents: {len(patient_group['documents'])}"
                )
                await audit_col.insert_one(patient_claim_audit.model_dump())
                
                created_claims.append({
                    "claim_id": patient_claim_id,
                    "patient_key": patient_group["patient_key"],
                    "patient_name": patient_group["patient_name"],
                    "documents_count": len(patient_group["documents"]),
                    "document_types": [doc["document_type"] for doc in patient_group["documents"]]
                })

            # Extract fields for each patient claim using SLM concurrently
            extraction_tasks = []
            for i, patient_group in enumerate(patient_groups["patients"]):
                patient_claim_id = created_claims[i]["claim_id"]
                extraction_tasks.append(merge_patient_extraction(patient_group["documents"]))
            
            # Execute all patient extractions concurrently
            extraction_results = await asyncio.gather(*extraction_tasks, return_exceptions=True)
            
            # Update each claim with its extraction results
            for i, patient_group in enumerate(patient_groups["patients"]):
                patient_claim_id = created_claims[i]["claim_id"]
                
                # Get the extraction result (could be an exception)
                result = extraction_results[i]
                if isinstance(result, Exception):
                    print(f"❌ Exception during patient extraction for {patient_claim_id}: {str(result)}")
                    # Create default extraction result in case of failure
                    extracted_claim = {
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
                    extraction_count, empty_count = 0, 0
                    
                    # Validate the default extraction result
                    validation_result = validate_claim(extracted_claim)
                    extracted_claim["validation"]["status"] = validation_result["status"]
                    extracted_claim["validation"]["missingFields"] = validation_result["missingFields"]
                    extracted_claim["validation"]["invalidFields"] = validation_result["invalidFields"]
                    extracted_claim["validation"]["humanReadableErrors"] = validation_result["humanReadableErrors"]
                    
                    # Set processing status - will be UNDER_REVIEW since all fields are empty
                    processing_status = UNDER_REVIEW
                else:
                    extracted_claim, extraction_count, empty_count = result
                    
                    # Validate the extracted claim
                    validation_result = validate_claim(extracted_claim)
                    extracted_claim["validation"]["status"] = validation_result["status"]
                    extracted_claim["validation"]["missingFields"] = validation_result["missingFields"]
                    extracted_claim["validation"]["invalidFields"] = validation_result["invalidFields"]
                    extracted_claim["validation"]["humanReadableErrors"] = validation_result["humanReadableErrors"]
                    
                    # Set processing status based on validation
                    processing_status = COMPLETED if validation_result["status"] == "valid" else UNDER_REVIEW
                
                # Update the claim in database with extracted fields and validation
                await claims_col.update_one(
                    {"claimId": patient_claim_id},
                    {"$set": {
                        "patient": extracted_claim.get("patient"),
                        "nominee": extracted_claim.get("nominee"),
                        "policy": extracted_claim.get("policy"),
                        "hospital": extracted_claim.get("hospital"),
                        "diagnosis": extracted_claim.get("diagnosis"),
                        "billing": extracted_claim.get("billing"),
                        "treatment": extracted_claim.get("treatment"),
                        "medications": extracted_claim.get("medications"),
                        "testResults": extracted_claim.get("testResults"),
                        "impression": extracted_claim.get("impression"),
                        "validation": extracted_claim.get("validation"),
                        "processingStatus": processing_status,
                        "updatedAt": now
                    }}
                )
                
                # Log extraction completion
                extraction_audit = AuditLog(
                    claimId=patient_claim_id,
                    action="EXTRACTION_DONE",
                    actorType="SYSTEM",
                    performedBy="system",
                    timestamp=now,
                    remarks=f"Extracted {extraction_count} fields, {empty_count} empty, overall score: {extracted_claim['validation']['overallScore']:.2f}"
                )
                await audit_col.insert_one(extraction_audit.model_dump())
                
                # Log validation completion
                issue_count = len(validation_result["missingFields"]) + len(validation_result["invalidFields"])
                validation_audit = AuditLog(
                    claimId=patient_claim_id,
                    action="VALIDATION_DONE",
                    actorType="SYSTEM",
                    performedBy="system",
                    timestamp=now,
                    remarks=f"Status: {validation_result['status']}, Issues: {issue_count}, Missing: {len(validation_result['missingFields'])}, Invalid: {len(validation_result['invalidFields'])}"
                )
                await audit_col.insert_one(validation_audit.model_dump())

            # Handle unmatched documents (attach to original claim)
            if patient_groups["unmatched"]:
                unmatched_text = []
                for doc in patient_groups["unmatched"]:
                    unmatched_text.append(doc["text"])
                unmatched_combined_text = f"\n\n{PAGE_SEPARATOR}\n\n".join(unmatched_text)
                
                # Update original claim with unmatched documents
                await claims_col.update_one(
                    {"claimId": claim_id},
                    {"$set": {"ocrText": unmatched_combined_text, "updatedAt": now}}
                )
            else:
                # Delete original claim if all documents were matched to patients
                await claims_col.delete_one({"claimId": claim_id})
        else:
            patient_groups = {"patients": [], "unmatched": []}
            created_claims = []
            # No patients found, keep original claim with all text
            await claims_col.update_one(
                {"claimId": claim_id},
                {"$set": {"ocrText": combined_ocr_text, "updatedAt": now}}
            )

    except Exception as e:
        traceback.print_exc()
        # fail_audit = AuditLog(
        #     claimId=claim_id,
        #     action="PIPELINE_FAILED",
        #     actorType="SYSTEM",
        #     performedBy="system",
        #     timestamp=datetime.now(timezone.utc).isoformat(),
        #     remarks=f"{type(e).__name__}: {str(e)}",
        # )
        # await audit_col.insert_one(fail_audit.model_dump())
        raise HTTPException(status_code=500, detail=f"Pipeline failed: {type(e).__name__}: {str(e)}")

    return {
        "job_id": job_id,
        "original_claim_id": claim_id,
        "status": "Processing", 
        "files_received": len(files),
        # "quality_check": quality_results,
        "patient_claims": created_claims if 'created_claims' in locals() else [],
        "unmatched_documents": len(patient_groups.get("unmatched", [])),
        "unmatched_details": [
            {
                "document_type": doc.get("document_type", "unknown"),
                "document_name": doc.get("document_name", "Untitled"),
                "text_preview": doc.get("text", "")[:100]
            }
            for doc in patient_groups.get("unmatched", [])
        ],
        "total_patients_found": len(patient_groups.get("patients", []))
    }


@router.get("")
async def list_claims(
    page: int = 1,
    page_size: int = 20,
    user: dict = Depends(any_role),
):
    claims_col = get_claims_collection()
    skip = (page - 1) * page_size
    cursor = claims_col.find({}, {"_id": 0}).skip(skip).limit(page_size)
    claims = await cursor.to_list(length=page_size)
    total = await claims_col.count_documents({})
    return {"page": page, "page_size": page_size, "total": total, "claims": claims}


@router.get("/{claim_id}")
async def get_claim(
    claim_id: str,
    user: dict = Depends(any_role),
):
    claims_col = get_claims_collection()
    claim = await claims_col.find_one({"claimId": claim_id}, {"_id": 0})
    if not claim:
        raise HTTPException(status_code=404, detail="Claim not found")
    return claim


@router.get("/{claim_id}/status")
async def get_claim_status(
    claim_id: str,
    user: dict = Depends(any_role),
):
    claims_col = get_claims_collection()
    claim = await claims_col.find_one(
        {"claimId": claim_id}, {"_id": 0, "claimId": 1, "processingStatus": 1, "updatedAt": 1}
    )
    if not claim:
        raise HTTPException(status_code=404, detail="Claim not found")
    return {
        "claimId": claim["claimId"],
        "processingStatus": claim["processingStatus"],
        "updatedAt": claim.get("updatedAt"),
    }


@router.get("/{claim_id}/audit")
async def get_claim_audit(
    claim_id: str,
    user: dict = Depends(any_role),
):
    audit_col = get_audit_collection()
    cursor = audit_col.find({"claimId": claim_id}, {"_id": 0}).sort("timestamp", 1)
    entries = await cursor.to_list(length=1000)
    return entries
