# Requirements Document

## Introduction

The Insurance Claim SLM Processor is a full-stack application that converts uploaded PDF insurance claim documents into validated, structured JSON using a small language model (SLM) pipeline. The system handles the complete document lifecycle: PDF upload via a React UI, quality assessment, image preprocessing, OCR via Amazon Textract, text normalization, claim separation and document classification, SLM-based field extraction, multi-document merging, JSON generation with field-level scoring, MongoDB persistence, and result display. The backend is built with FastAPI orchestrating the pipeline, and the frontend is a React application for upload and result visualization.

## Glossary

- **Application**: The FastAPI backend service named "insurance-claim-processor"
- **Pipeline**: The end-to-end processing flow from PDF upload to structured JSON output
- **Claim**: A data record representing an insurance claim containing patient, hospital, admission, billing, document, and validation information
- **AuditLog**: A data record tracking events and actions performed on claims
- **Motor_Client**: The async MongoDB driver client used by the Application
- **Health_Endpoint**: The GET /health route that reports database connectivity status
- **Claims_Collection**: The MongoDB collection storing Claim documents
- **AuditLog_Collection**: The MongoDB collection storing AuditLog documents
- **Quality_Checker**: The module that evaluates PDF page image quality (DPI, blur, noise, skew, contrast)
- **Preprocessor**: The module using OpenCV/Pillow that performs deskew, denoise, contrast enhancement, and sharpening on poor-quality images
- **OCR_Engine**: The Amazon Textract integration that extracts text, page structure, and confidence scores from document images
- **Normalizer**: The module that cleans and standardizes extracted text (spacing, dates, currency, phone formats)
- **Classifier**: The module that separates pages into individual claims and classifies document types (claim form, bill, discharge summary, prescription, medical report)
- **SLM_Extractor**: The small language model (Phi-4 Mini, Qwen, Gemma, or Llama) that extracts structured fields from classified documents
- **Merger**: The module that combines extracted data from multiple documents into a single unified claim record
- **JSON_Generator**: The module that produces the standardized claim JSON output with validation and field scoring
- **React_UI**: The React frontend application for PDF upload and result display
- **Field_Score**: A numeric value between 0.0 and 1.0 representing evidence-based reliability of an extracted field
- **Processing_Status**: The current state of a claim in the pipeline (uploading, quality_check, preprocessing, ocr, normalizing, classifying, extracting, merging, generating, complete, error)

## Requirements

### Requirement 1: Project Structure

**User Story:** As a developer, I want a well-organized folder structure, so that I can navigate and maintain the codebase easily.

#### Acceptance Criteria

1. THE Application SHALL organize source code under an `app/` directory at the project root containing `main.py`, `db.py`, a `models/` Python package (with `__init__.py`), and a `routes/` Python package (with `__init__.py`)
2. THE Application SHALL use `app/main.py` as the FastAPI application entry point that creates the FastAPI app instance and registers route handlers
3. THE Application SHALL use `app/db.py` for MongoDB connection setup using Motor
4. THE Application SHALL use `app/models/` to define Pydantic data models
5. THE Application SHALL use `app/routes/` to define API route handlers
6. THE Application SHALL include a `requirements.txt` file at the project root listing all Python dependencies with pinned versions
7. THE Application SHALL organize pipeline processing modules under an `app/pipeline/` Python package containing separate modules for quality check, preprocessing, OCR, normalization, classification, extraction, merging, and JSON generation

### Requirement 2: MongoDB Connection

**User Story:** As a developer, I want an async MongoDB connection using Motor, so that the application can persist and retrieve data efficiently.

#### Acceptance Criteria

1. THE Motor_Client SHALL connect to a MongoDB instance using an async Motor client configured with a connection URI read from the `MONGODB_URI` environment variable and a database name read from the `MONGODB_DB_NAME` environment variable
2. THE Motor_Client SHALL expose a reference to the Claims_Collection named `claims`
3. THE Motor_Client SHALL expose a reference to the AuditLog_Collection named `audit_log`
4. IF the MongoDB connection fails, THEN THE Motor_Client SHALL raise an error with a message that includes the reason for the failure
5. IF the `MONGODB_URI` or `MONGODB_DB_NAME` environment variable is not set, THEN THE Motor_Client SHALL raise an error indicating which variable is missing
6. THE Motor_Client SHALL use a server selection timeout of 5 seconds when establishing the connection

### Requirement 3: Claim Data Model

**User Story:** As a developer, I want a structured Claim model, so that insurance claim data is validated and consistent.

#### Acceptance Criteria

1. THE Application SHALL define a Claim Pydantic model with a `claim_id` string field that has a maximum length of 64 characters
2. THE Application SHALL define a nested `patient` object on the Claim model containing `name` (string, max 128 characters), `policy_no` (string, max 32 characters), `dob` (date), and `contact` (string, max 64 characters) fields
3. THE Application SHALL define a nested `hospital` object on the Claim model containing `name` (string, max 128 characters) and `address` (string, max 256 characters) fields
4. THE Application SHALL define a nested `admission` object on the Claim model containing `date` (date), `discharge_date` (date), and `diagnosis` (string, max 256 characters) fields
5. THE Application SHALL define a nested `billing` object on the Claim model containing `amount` (numeric, minimum 0.01), `currency` (string, exactly 3 characters), and `itemized` (list of objects each containing a `description` string and an `amount` numeric field) fields
6. THE Application SHALL define a `documents` field on the Claim model as a list of objects each containing `type` (string with allowed values "claim_form", "bill", "discharge_summary", "prescription", "medical_report") and `page_range` (string, max 32 characters) fields
7. THE Application SHALL define a nested `validation` object on the Claim model containing `status` (string with allowed values "pending", "valid", "invalid"), `missing_fields` (list of strings), `field_scores` (mapping of string keys to numeric values between 0.0 and 1.0), and `overall_score` (numeric between 0.0 and 1.0) fields
8. THE Application SHALL define `created_at` and `updated_at` datetime fields on the Claim model that default to the current UTC datetime on creation
9. THE Application SHALL define a `processing_status` field on the Claim model with allowed values corresponding to each Pipeline stage (uploading, quality_check, preprocessing, ocr, normalizing, classifying, extracting, merging, generating, complete, error)
10. IF a Claim is instantiated with data that violates field type or constraint rules, THEN THE Application SHALL raise a Pydantic validation error indicating which fields failed validation

### Requirement 4: AuditLog Data Model

**User Story:** As a developer, I want a structured AuditLog model, so that all claim-related events are tracked consistently.

#### Acceptance Criteria

1. THE Application SHALL define an AuditLog Pydantic model with a `log_id` string field that serves as the unique identifier for each audit entry
2. THE Application SHALL define `claim_id`, `event`, `step`, `status`, and `actor` as required string fields on the AuditLog model
3. THE Application SHALL define `details` and `error_reason` as optional string fields on the AuditLog model that default to None when not provided
4. THE Application SHALL define a `timestamp` datetime field on the AuditLog model that defaults to the current UTC time when not explicitly provided
5. IF an AuditLog entry is created without a `log_id`, THEN THE Application SHALL auto-generate a unique string identifier for the `log_id` field

### Requirement 5: Health Check Endpoint

**User Story:** As a developer, I want a health endpoint, so that I can verify the MongoDB connection is operational.

#### Acceptance Criteria

1. WHEN a GET request is sent to `/health`, THE Health_Endpoint SHALL return a JSON response containing a `status` string field within 5 seconds
2. IF the MongoDB connection is active, THEN THE Health_Endpoint SHALL return HTTP 200 with a `status` field value of `"ok"`
3. IF the MongoDB connection is unavailable, THEN THE Health_Endpoint SHALL return HTTP 503 with a `status` field value of `"error"`

### Requirement 6: Code Style

**User Story:** As a developer, I want simple flat code without docstrings, so that the codebase remains concise and readable.

#### Acceptance Criteria

1. THE Application SHALL keep function bodies at a maximum nesting depth of 2 levels (e.g., a function containing a loop containing a conditional) and SHALL NOT use class inheritance hierarchies
2. THE Application SHALL omit docstrings from all modules, classes, and functions
3. THE Application SHALL include inline comments of no more than 80 characters each, placed only on lines containing non-obvious logic such as workarounds, business rules, or non-trivial transformations
4. THE Application SHALL define functions with no more than 30 lines of code each, excluding blank lines and comments

### Requirement 7: PDF Upload API

**User Story:** As a claims operator, I want to upload one or more PDF files through the UI, so that I can submit insurance claim documents for processing.

#### Acceptance Criteria

1. WHEN a POST request with one or more PDF files is sent to `/api/claims/upload`, THE Application SHALL accept the files and return a JSON response containing a `job_id` string and a `status` field set to "uploading"
2. THE Application SHALL support uploading multiple PDF files in a single request to handle multi-document claims
3. THE Application SHALL support PDFs containing claims from a single patient or multiple patients in one upload
4. IF a file with a MIME type other than `application/pdf` is uploaded, THEN THE Application SHALL return HTTP 400 with an error message indicating only PDF files are accepted
5. IF an uploaded PDF exceeds 50 MB in size, THEN THE Application SHALL return HTTP 413 with an error message indicating the file size limit
6. WHEN files are successfully uploaded, THE Application SHALL store the raw PDF bytes in a temporary processing directory and create an initial Claim record with `processing_status` set to "uploading"
7. WHEN upload completes, THE Application SHALL create an AuditLog entry with `event` set to "upload_complete" and `step` set to "upload"

### Requirement 8: PDF Quality Check

**User Story:** As a system operator, I want uploaded PDFs to be assessed for image quality, so that poor-quality documents are preprocessed before OCR to improve extraction accuracy.

#### Acceptance Criteria

1. WHEN a PDF is uploaded, THE Quality_Checker SHALL convert each page to an image and evaluate DPI, blur level, noise level, skew angle, and contrast ratio
2. THE Quality_Checker SHALL classify each page as "good" quality when DPI is at least 200, blur score is below a configurable threshold, noise level is below a configurable threshold, skew angle is less than 5 degrees, and contrast ratio exceeds a configurable minimum
3. IF a page is classified as "good" quality, THEN THE Quality_Checker SHALL route that page directly to the OCR_Engine without preprocessing
4. IF a page is classified as "poor" quality, THEN THE Quality_Checker SHALL route that page to the Preprocessor before OCR
5. WHEN quality check completes for all pages, THE Application SHALL update the Claim `processing_status` to "quality_check" and create an AuditLog entry with `step` set to "quality_check" including per-page quality scores in `details`
6. IF page conversion fails for a PDF, THEN THE Quality_Checker SHALL mark the page as "unreadable" and include the error reason in the AuditLog entry

### Requirement 9: Image Preprocessing

**User Story:** As a system operator, I want poor-quality document images to be enhanced, so that OCR accuracy is maximized for degraded scans.

#### Acceptance Criteria

1. WHEN a page image is routed to the Preprocessor, THE Preprocessor SHALL apply deskew correction to straighten the image within 1 degree of true horizontal
2. THE Preprocessor SHALL apply denoising using OpenCV or Pillow to reduce noise artifacts while preserving text edges
3. THE Preprocessor SHALL apply contrast enhancement to ensure text is clearly distinguishable from the background
4. THE Preprocessor SHALL apply sharpening to improve text edge definition for OCR
5. WHEN preprocessing completes for a page, THE Preprocessor SHALL output the enhanced image in a format suitable for the OCR_Engine (PNG or TIFF, minimum 200 DPI)
6. THE Preprocessor SHALL process each page within 10 seconds on standard hardware
7. WHEN all pages requiring preprocessing are complete, THE Application SHALL update the Claim `processing_status` to "preprocessing" and create an AuditLog entry with `step` set to "preprocessing"

### Requirement 10: OCR Processing

**User Story:** As a system operator, I want document images to be processed through Amazon Textract, so that text content is extracted with confidence scores for downstream processing.

#### Acceptance Criteria

1. WHEN a page image (either good-quality or preprocessed) is ready, THE OCR_Engine SHALL submit the image to Amazon Textract for text extraction
2. THE OCR_Engine SHALL retrieve extracted text content, page structure (lines and words), and per-word confidence scores from the Textract response
3. THE OCR_Engine SHALL organize extracted data by page number, preserving reading order
4. IF Textract returns a confidence score below 0.5 for any word, THEN THE OCR_Engine SHALL flag that word as low-confidence in the output
5. IF the Textract API call fails, THEN THE OCR_Engine SHALL retry up to 3 times with exponential backoff starting at 1 second
6. IF all retries fail, THEN THE OCR_Engine SHALL mark the page as "ocr_failed" and create an AuditLog entry with `step` set to "ocr" and `error_reason` containing the failure message
7. WHEN OCR completes for all pages in a job, THE Application SHALL update the Claim `processing_status` to "ocr" and create an AuditLog entry with `step` set to "ocr" including average confidence score in `details`

### Requirement 11: Text Normalization

**User Story:** As a system operator, I want raw OCR text to be cleaned and standardized, so that downstream extraction operates on consistent formatted data.

#### Acceptance Criteria

1. WHEN OCR text is available, THE Normalizer SHALL remove extra whitespace by collapsing multiple spaces into single spaces and trimming leading and trailing whitespace from each line
2. THE Normalizer SHALL normalize date formats to ISO 8601 (YYYY-MM-DD) by detecting common date patterns (MM/DD/YYYY, DD-MM-YYYY, Month DD YYYY, DD/MM/YY)
3. THE Normalizer SHALL normalize currency amounts to a standard format with two decimal places and a currency code prefix (e.g., "INR 1,250.00")
4. THE Normalizer SHALL normalize phone numbers to E.164 format when a country code is detectable, or to a consistent 10-digit format otherwise
5. THE Normalizer SHALL preserve the original text alongside normalized text for traceability
6. WHEN normalization completes, THE Application SHALL update the Claim `processing_status` to "normalizing" and create an AuditLog entry with `step` set to "normalization"
7. FOR ALL normalized text outputs, parsing then formatting then parsing SHALL produce an equivalent result (round-trip property for date, currency, and phone normalizers)

### Requirement 12: Claim Separation and Document Classification

**User Story:** As a system operator, I want multi-document uploads to be separated into individual claims and each page classified by document type, so that the SLM extracts fields from the correct context.

#### Acceptance Criteria

1. WHEN normalized text from a multi-page upload is ready, THE Classifier SHALL group pages that belong to the same claim based on matching patient identifiers, policy numbers, or claim reference numbers found in the text
2. THE Classifier SHALL assign each page a document type from the allowed set: "claim_form", "bill", "discharge_summary", "prescription", "medical_report"
3. IF a page cannot be classified with confidence above 0.7, THEN THE Classifier SHALL assign the document type "unclassified" and flag it for review
4. THE Classifier SHALL produce a mapping of claim groups, where each group contains ordered pages with their assigned document types
5. WHEN classification completes, THE Application SHALL update each Claim record's `documents` field with the classified page ranges and types
6. WHEN classification completes, THE Application SHALL update the Claim `processing_status` to "classifying" and create an AuditLog entry with `step` set to "classification" including the number of claims detected and document type distribution in `details`

### Requirement 13: SLM-Based Field Extraction

**User Story:** As a system operator, I want a small language model to extract structured claim fields from classified documents, so that claim data is captured without expensive large model hosting.

#### Acceptance Criteria

1. WHEN classified document text is ready, THE SLM_Extractor SHALL send the text to a configured SLM (Phi-4 Mini, Qwen, Gemma, or Llama) with a structured extraction prompt
2. THE SLM_Extractor SHALL extract patient information (name, policy number, date of birth, contact), hospital information (name, address), admission details (date, discharge date, diagnosis), and billing information (amount, currency, itemized charges) from each document
3. THE SLM_Extractor SHALL process each classified document independently, using the document type to select the appropriate extraction prompt template
4. THE SLM_Extractor SHALL produce structured output conforming to the Claim model field schemas
5. IF the SLM returns output that cannot be parsed into valid structured fields, THEN THE SLM_Extractor SHALL retry with a simplified prompt up to 2 times before marking the extraction as "partial"
6. WHEN extraction completes for a document, THE SLM_Extractor SHALL include a per-field confidence indicator based on evidence found in the source text
7. WHEN extraction completes for all documents in a claim group, THE Application SHALL update the Claim `processing_status` to "extracting" and create an AuditLog entry with `step` set to "extraction"
8. THE SLM_Extractor SHALL support configurable model selection through an environment variable `SLM_MODEL_NAME` defaulting to "phi-4-mini"

### Requirement 14: Multi-Document Merge

**User Story:** As a system operator, I want extracted data from multiple documents to be merged into a single claim record, so that a complete claim is assembled from all available evidence.

#### Acceptance Criteria

1. WHEN extraction results from multiple documents of the same claim are available, THE Merger SHALL combine fields into a single unified claim record
2. THE Merger SHALL resolve field conflicts by preferring the value with the highest evidence-based Field_Score
3. IF the same field is extracted from multiple documents with equal confidence, THEN THE Merger SHALL prefer the value from the document type with higher authority (claim_form > discharge_summary > bill > prescription > medical_report)
4. THE Merger SHALL compute a final Field_Score for each merged field based on the number of corroborating sources and extraction confidence
5. THE Merger SHALL identify and list fields that are missing from all source documents in the `missing_fields` array of the Claim validation object
6. WHEN merging completes, THE Application SHALL update the Claim `processing_status` to "merging" and create an AuditLog entry with `step` set to "merge" including the count of merged documents and conflict resolutions in `details`

### Requirement 15: JSON Generation and Validation

**User Story:** As a system operator, I want the merged claim data to be output as validated JSON with field scoring, so that downstream systems receive reliable structured data with quality indicators.

#### Acceptance Criteria

1. WHEN merged claim data is available, THE JSON_Generator SHALL produce a JSON document conforming to the Claim model schema
2. THE JSON_Generator SHALL compute an `overall_score` as the weighted average of all Field_Scores in the claim, with mandatory fields weighted at 2x optional fields
3. THE JSON_Generator SHALL set the claim `validation.status` to "valid" when all mandatory fields are present and overall_score is above 0.7
4. THE JSON_Generator SHALL set the claim `validation.status` to "invalid" when any mandatory field is missing or overall_score is below 0.4
5. THE JSON_Generator SHALL set the claim `validation.status` to "pending" when overall_score is between 0.4 and 0.7 inclusive, indicating manual review is recommended
6. THE JSON_Generator SHALL validate all dates, amounts, and identifier formats against expected patterns before finalizing the output
7. WHEN JSON generation completes, THE Application SHALL store the final Claim document in the Claims_Collection and update `processing_status` to "complete"
8. WHEN JSON generation completes, THE Application SHALL create an AuditLog entry with `step` set to "json_generation" including the overall_score and validation status in `details`
9. FOR ALL valid Claim objects, serializing to JSON then deserializing back to a Claim object SHALL produce an equivalent object (round-trip property)

### Requirement 16: Data Storage and Retrieval

**User Story:** As a claims operator, I want processed claims stored in MongoDB and retrievable via API, so that I can review past claims and their processing history.

#### Acceptance Criteria

1. WHEN a claim completes processing, THE Application SHALL store the complete Claim document in the Claims_Collection with all extracted fields, validation results, and field scores
2. WHEN a GET request is sent to `/api/claims`, THE Application SHALL return a paginated list of claims with default page size of 20 and support for `page` and `page_size` query parameters
3. WHEN a GET request is sent to `/api/claims/{claim_id}`, THE Application SHALL return the full Claim document including all nested objects
4. IF a GET request references a `claim_id` that does not exist, THEN THE Application SHALL return HTTP 404 with an error message
5. WHEN a GET request is sent to `/api/claims/{claim_id}/audit`, THE Application SHALL return all AuditLog entries for that claim ordered by timestamp ascending
6. THE Application SHALL store exactly one claim document per processed claim in the Claims_Collection (single collection design)

### Requirement 17: Processing Status API

**User Story:** As a claims operator, I want to check the real-time processing status of submitted claims, so that I know when results are ready or if errors occurred.

#### Acceptance Criteria

1. WHEN a GET request is sent to `/api/claims/{claim_id}/status`, THE Application SHALL return a JSON response containing `claim_id`, `processing_status`, and `updated_at` fields
2. THE Application SHALL update the `processing_status` field on the Claim document each time the claim advances to a new Pipeline stage
3. IF a pipeline step fails, THEN THE Application SHALL set `processing_status` to "error" and create an AuditLog entry with `error_reason` containing the failure details
4. WHEN a claim's `processing_status` changes, THE Application SHALL update the `updated_at` timestamp on the Claim document

### Requirement 18: React UI - PDF Upload

**User Story:** As a claims operator, I want a web interface to upload PDF documents, so that I can submit claims without using API tools directly.

#### Acceptance Criteria

1. THE React_UI SHALL provide a file upload component that accepts one or more PDF files via drag-and-drop or file browser selection
2. THE React_UI SHALL display the selected file names and sizes before upload confirmation
3. WHEN the user confirms upload, THE React_UI SHALL send the files to the `/api/claims/upload` endpoint and display a progress indicator
4. IF the upload fails, THEN THE React_UI SHALL display an error message with the reason returned by the API
5. WHEN upload succeeds, THE React_UI SHALL navigate to a processing status view showing the claim's progress through the Pipeline

### Requirement 19: React UI - Results Display

**User Story:** As a claims operator, I want to view extracted claim data and processing status in the UI, so that I can review results and identify issues without reading raw JSON.

#### Acceptance Criteria

1. THE React_UI SHALL display the extracted JSON claim data in a structured, readable format with sections for patient, hospital, admission, billing, documents, and validation
2. THE React_UI SHALL display the processing status with a visual indicator showing which Pipeline stage the claim is currently in or has completed
3. THE React_UI SHALL display Field_Scores next to each extracted field using a color-coded indicator (green for score above 0.7, yellow for 0.4 to 0.7, red for below 0.4)
4. THE React_UI SHALL display validation results including missing fields, overall score, and validation status
5. IF the claim has `error_reason` entries in its AuditLog, THEN THE React_UI SHALL display the error details in a dedicated error section
6. THE React_UI SHALL provide an export button that downloads the complete claim JSON as a file
7. THE React_UI SHALL display a list of all processed claims with filtering by validation status and sorting by date
