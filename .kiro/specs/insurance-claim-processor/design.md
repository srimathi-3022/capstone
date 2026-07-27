# Design Document: Insurance Claim SLM Processor

## Overview

The Insurance Claim SLM Processor is a full-stack application that transforms uploaded PDF insurance claim documents into validated, structured JSON through an 11-step processing pipeline. The system combines Amazon Textract OCR with Small Language Models (SLMs) running locally via Ollama/vLLM for intelligent field extraction, producing scored and validated claim records stored in MongoDB.

The architecture follows a modular pipeline pattern where each processing stage is an independent async module orchestrated by a central pipeline runner. The FastAPI backend handles HTTP concerns, MongoDB persistence, and pipeline orchestration, while the React frontend provides upload and result visualization interfaces.

Key design decisions:
- **Async-first**: All I/O operations (MongoDB, Textract, SLM inference) are async using Motor, aioboto3, and httpx
- **Pipeline modularity**: Each processing step is a standalone module with a consistent interface
- **Evidence-based scoring**: Field scores are derived from source document evidence, not from LLM confidence values
- **Document authority hierarchy**: Merge conflicts resolved by document type priority (claim_form > discharge_summary > bill > prescription > medical_report)
- **Single collection design**: All claim data stored in a single `claims` MongoDB collection for simplicity

## Architecture

### High-Level System Architecture

```mermaid
graph TB
    subgraph Frontend
        UI[React UI]
    end
    
    subgraph Backend["FastAPI Backend"]
        API[API Routes]
        Pipeline[Pipeline Orchestrator]
        DB[MongoDB Driver - Motor]
    end
    
    subgraph Pipeline_Modules["Processing Pipeline"]
        QC[Quality Checker]
        PP[Preprocessor]
        OCR[OCR Engine]
        NRM[Normalizer]
        CLS[Classifier]
        EXT[SLM Extractor]
        MRG[Merger]
        JSN[JSON Generator]
    end
    
    subgraph External_Services
        Textract[Amazon Textract]
        SLM[SLM via Ollama/vLLM]
        MongoDB[(MongoDB)]
    end
    
    UI -->|HTTP/REST| API
    API --> Pipeline
    API --> DB
    Pipeline --> QC
    QC -->|good quality| OCR
    QC -->|poor quality| PP
    PP --> OCR
    OCR --> NRM
    NRM --> CLS
    CLS --> EXT
    EXT --> MRG
    MRG --> JSN
    JSN --> DB
    
    OCR -->|API calls| Textract
    EXT -->|inference| SLM
    DB -->|async I/O| MongoDB
```

### Data Flow

```mermaid
sequenceDiagram
    participant U as React UI
    participant A as FastAPI
    participant P as Pipeline
    participant T as Textract
    participant S as SLM (Ollama)
    participant M as MongoDB

    U->>A: POST /api/claims/upload (PDF files)
    A->>M: Create Claim (status: uploading)
    A->>U: {job_id, status: uploading}
    A->>P: Start pipeline async
    
    P->>P: Quality Check pages
    P->>M: Update status: quality_check
    
    P->>P: Preprocess poor pages
    P->>M: Update status: preprocessing
    
    P->>T: Submit pages for OCR
    T-->>P: Text + confidence scores
    P->>M: Update status: ocr
    
    P->>P: Normalize text
    P->>M: Update status: normalizing
    
    P->>P: Classify & separate claims
    P->>M: Update status: classifying
    
    P->>S: Extract fields (structured prompts)
    S-->>P: Extracted field JSON
    P->>M: Update status: extracting
    
    P->>P: Merge multi-doc fields
    P->>M: Update status: merging
    
    P->>P: Generate & validate JSON
    P->>M: Store final claim (status: complete)
    
    U->>A: GET /api/claims/{id}/status
    A->>M: Query status
    A->>U: {status: complete}
    
    U->>A: GET /api/claims/{id}
    A->>M: Query claim
    A->>U: Full claim JSON
```

### Project Structure

```
insurance_claim/
├── app/
│   ├── __init__.py
│   ├── main.py                  # FastAPI app creation, lifespan, router registration
│   ├── db.py                    # Motor client setup, collection references
│   ├── config.py                # Environment variable loading and validation
│   ├── models/
│   │   ├── __init__.py
│   │   ├── claim.py             # Claim Pydantic model with nested objects
│   │   └── audit_log.py         # AuditLog Pydantic model
│   ├── routes/
│   │   ├── __init__.py
│   │   ├── health.py            # GET /health
│   │   ├── claims.py            # Claims CRUD and upload endpoints
│   │   └── status.py            # Processing status endpoint
│   └── pipeline/
│       ├── __init__.py
│       ├── orchestrator.py      # Pipeline runner coordinating all steps
│       ├── quality_check.py     # DPI, blur, noise, skew, contrast assessment
│       ├── preprocessing.py     # Deskew, denoise, contrast, sharpen
│       ├── ocr.py               # Amazon Textract integration
│       ├── normalization.py     # Text cleaning, date/currency/phone normalization
│       ├── classification.py    # Claim separation and document type classification
│       ├── extraction.py        # SLM-based field extraction
│       ├── merge.py             # Multi-document field merging
│       └── json_generation.py   # Final JSON output with scoring and validation
├── frontend/
│   ├── package.json
│   ├── src/
│   │   ├── App.tsx
│   │   ├── components/
│   │   │   ├── FileUpload.tsx
│   │   │   ├── ProcessingStatus.tsx
│   │   │   ├── ClaimDetail.tsx
│   │   │   ├── ClaimList.tsx
│   │   │   ├── FieldScoreIndicator.tsx
│   │   │   └── ValidationSummary.tsx
│   │   ├── services/
│   │   │   └── api.ts
│   │   └── types/
│   │       └── claim.ts
│   └── public/
├── requirements.txt
├── .env.example
└── README.md
```

## Components and Interfaces

### Backend Components

#### 1. FastAPI Application (`app/main.py`)

Creates the FastAPI instance with CORS middleware, registers route handlers, and manages the application lifespan (MongoDB connection startup/shutdown).

```python
# Interface
app = FastAPI(title="Insurance Claim SLM Processor")
# Lifespan manages Motor client connection lifecycle
# Routes: /health, /api/claims/*, /api/claims/{id}/status, /api/claims/{id}/audit
```

#### 2. Database Module (`app/db.py`)

Manages the async Motor client connection. Validates required environment variables on initialization and provides collection references.

```python
# Interface
async def connect_db() -> None
async def close_db() -> None
def get_claims_collection() -> AsyncIOMotorCollection
def get_audit_collection() -> AsyncIOMotorCollection
```

#### 3. Configuration (`app/config.py`)

Loads and validates environment variables with defaults where appropriate.

```python
# Interface
class Settings:
    MONGODB_URI: str              # Required
    MONGODB_DB_NAME: str          # Required
    SLM_MODEL_NAME: str           # Default: "phi-4-mini"
    SLM_ENDPOINT: str             # Default: "http://localhost:11434"
    AWS_REGION: str               # Default: "us-east-1"
    MAX_UPLOAD_SIZE_MB: int       # Default: 50
    TEMP_DIR: str                 # Default: "/tmp/claims_processing"
    QUALITY_BLUR_THRESHOLD: float # Default: 100.0
    QUALITY_NOISE_THRESHOLD: float # Default: 0.05
    QUALITY_CONTRAST_MIN: float   # Default: 0.3
```

#### 4. Pipeline Orchestrator (`app/pipeline/orchestrator.py`)

Coordinates the sequential execution of pipeline stages for a given job. Updates processing status and creates audit log entries at each stage transition.

```python
# Interface
async def run_pipeline(job_id: str, pdf_paths: list[str]) -> str
# Returns claim_id on success, raises PipelineError on failure
```

#### 5. Quality Checker (`app/pipeline/quality_check.py`)

Evaluates page image quality metrics to determine if preprocessing is needed.

```python
# Interface
@dataclass
class PageQuality:
    page_num: int
    dpi: int
    blur_score: float
    noise_level: float
    skew_angle: float
    contrast_ratio: float
    classification: str  # "good" | "poor" | "unreadable"

async def check_quality(page_images: list[bytes]) -> list[PageQuality]
```

#### 6. Preprocessor (`app/pipeline/preprocessing.py`)

Enhances poor-quality images using OpenCV/Pillow operations.

```python
# Interface
async def preprocess_page(image_bytes: bytes, quality: PageQuality) -> bytes
# Returns enhanced image as PNG bytes
```

#### 7. OCR Engine (`app/pipeline/ocr.py`)

Integrates with Amazon Textract for text extraction with retry logic.

```python
# Interface
@dataclass
class OCRWord:
    text: str
    confidence: float
    is_low_confidence: bool  # True if confidence < 0.5

@dataclass
class OCRPage:
    page_num: int
    lines: list[str]
    words: list[OCRWord]
    raw_text: str
    avg_confidence: float

async def extract_text(page_images: list[bytes]) -> list[OCRPage]
```

#### 8. Normalizer (`app/pipeline/normalization.py`)

Cleans and standardizes OCR text output.

```python
# Interface
@dataclass
class NormalizedText:
    page_num: int
    original_text: str
    normalized_text: str

def normalize_text(raw_text: str) -> str
def normalize_date(text: str) -> str | None        # Returns ISO 8601 or None
def normalize_currency(text: str) -> str | None    # Returns "INR 1,250.00" format or None
def normalize_phone(text: str) -> str | None       # Returns E.164 or 10-digit format or None

async def normalize_pages(ocr_pages: list[OCRPage]) -> list[NormalizedText]
```

#### 9. Classifier (`app/pipeline/classification.py`)

Groups pages into claims and classifies document types.

```python
# Interface
@dataclass
class ClassifiedPage:
    page_num: int
    document_type: str  # claim_form | bill | discharge_summary | prescription | medical_report | unclassified
    confidence: float

@dataclass
class ClaimGroup:
    group_id: str
    patient_identifier: str
    pages: list[ClassifiedPage]

async def classify_pages(normalized_pages: list[NormalizedText]) -> list[ClaimGroup]
```

#### 10. SLM Extractor (`app/pipeline/extraction.py`)

Sends classified text to the configured SLM for structured field extraction.

```python
# Interface
@dataclass
class ExtractedFields:
    document_type: str
    fields: dict       # Extracted key-value pairs matching Claim model structure
    field_scores: dict[str, float]  # Evidence-based score per field
    is_partial: bool   # True if extraction was incomplete after retries

async def extract_fields(
    text: str, 
    document_type: str, 
    model_name: str
) -> ExtractedFields
```

#### 11. Merger (`app/pipeline/merge.py`)

Combines extraction results from multiple documents into a unified claim.

```python
# Interface
@dataclass
class MergeResult:
    merged_fields: dict
    field_scores: dict[str, float]
    missing_fields: list[str]
    conflict_count: int

def merge_extractions(extractions: list[ExtractedFields]) -> MergeResult
```

#### 12. JSON Generator (`app/pipeline/json_generation.py`)

Produces the final validated JSON claim with scoring.

```python
# Interface
@dataclass
class GenerationResult:
    claim_dict: dict
    overall_score: float
    validation_status: str  # "valid" | "invalid" | "pending"
    missing_fields: list[str]

def generate_claim_json(merge_result: MergeResult) -> GenerationResult
def compute_overall_score(field_scores: dict[str, float]) -> float
```

### Frontend Components

| Component | Responsibility |
|-----------|---------------|
| `FileUpload` | Drag-and-drop/browse PDF upload with file list preview |
| `ProcessingStatus` | Visual pipeline stage indicator with polling |
| `ClaimDetail` | Structured display of extracted claim data |
| `ClaimList` | Paginated list with status filtering and date sorting |
| `FieldScoreIndicator` | Color-coded score badge (green/yellow/red) |
| `ValidationSummary` | Missing fields, overall score, validation status display |

### API Endpoints

| Method | Path | Description | Request | Response |
|--------|------|-------------|---------|----------|
| GET | `/health` | Health check | — | `{status: "ok"\|"error"}` |
| POST | `/api/claims/upload` | Upload PDFs | multipart/form-data (files) | `{job_id, status}` |
| GET | `/api/claims` | List claims | `?page=1&page_size=20&status=valid` | Paginated claims array |
| GET | `/api/claims/{claim_id}` | Get claim detail | — | Full Claim object |
| GET | `/api/claims/{claim_id}/status` | Get processing status | — | `{claim_id, processing_status, updated_at}` |
| GET | `/api/claims/{claim_id}/audit` | Get audit trail | — | Array of AuditLog entries |

## Data Models

### Claim Model (Pydantic)

```python
from pydantic import BaseModel, Field
from datetime import date, datetime
from typing import Optional
from enum import Enum

class ProcessingStatus(str, Enum):
    UPLOADING = "uploading"
    QUALITY_CHECK = "quality_check"
    PREPROCESSING = "preprocessing"
    OCR = "ocr"
    NORMALIZING = "normalizing"
    CLASSIFYING = "classifying"
    EXTRACTING = "extracting"
    MERGING = "merging"
    GENERATING = "generating"
    COMPLETE = "complete"
    ERROR = "error"

class Patient(BaseModel):
    name: str = Field(max_length=128)
    policy_no: str = Field(max_length=32)
    dob: date
    contact: str = Field(max_length=64)

class Hospital(BaseModel):
    name: str = Field(max_length=128)
    address: str = Field(max_length=256)

class Admission(BaseModel):
    date: date
    discharge_date: date
    diagnosis: str = Field(max_length=256)

class BillingItem(BaseModel):
    description: str
    amount: float = Field(gt=0)

class Billing(BaseModel):
    amount: float = Field(ge=0.01)
    currency: str = Field(min_length=3, max_length=3)
    itemized: list[BillingItem] = []

class DocumentInfo(BaseModel):
    type: str = Field(pattern="^(claim_form|bill|discharge_summary|prescription|medical_report)$")
    page_range: str = Field(max_length=32)

class ValidationResult(BaseModel):
    status: str = Field(pattern="^(pending|valid|invalid)$")
    missing_fields: list[str] = []
    field_scores: dict[str, float] = {}
    overall_score: float = Field(ge=0.0, le=1.0)

class Claim(BaseModel):
    claim_id: str = Field(max_length=64)
    patient: Optional[Patient] = None
    hospital: Optional[Hospital] = None
    admission: Optional[Admission] = None
    billing: Optional[Billing] = None
    documents: list[DocumentInfo] = []
    validation: ValidationResult = ValidationResult(
        status="pending", overall_score=0.0
    )
    processing_status: ProcessingStatus = ProcessingStatus.UPLOADING
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
```

### AuditLog Model (Pydantic)

```python
from pydantic import BaseModel, Field
from datetime import datetime
from typing import Optional
import uuid

class AuditLog(BaseModel):
    log_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    claim_id: str
    event: str
    step: str
    status: str
    actor: str
    details: Optional[str] = None
    error_reason: Optional[str] = None
    timestamp: datetime = Field(default_factory=datetime.utcnow)
```

### MongoDB Collections Schema

**Collection: `claims`**
```json
{
  "_id": ObjectId,
  "claim_id": "CLM-20240115-001",
  "patient": { "name": "...", "policy_no": "...", "dob": ISODate, "contact": "..." },
  "hospital": { "name": "...", "address": "..." },
  "admission": { "date": ISODate, "discharge_date": ISODate, "diagnosis": "..." },
  "billing": { "amount": 15000.00, "currency": "INR", "itemized": [...] },
  "documents": [{ "type": "claim_form", "page_range": "1-3" }],
  "validation": { "status": "valid", "missing_fields": [], "field_scores": {...}, "overall_score": 0.85 },
  "processing_status": "complete",
  "created_at": ISODate,
  "updated_at": ISODate
}
```
Indexes: `claim_id` (unique), `processing_status`, `validation.status`, `created_at`

**Collection: `audit_log`**
```json
{
  "_id": ObjectId,
  "log_id": "uuid-string",
  "claim_id": "CLM-20240115-001",
  "event": "upload_complete",
  "step": "upload",
  "status": "success",
  "actor": "system",
  "details": "2 files, 8 pages total",
  "error_reason": null,
  "timestamp": ISODate
}
```
Indexes: `claim_id`, `timestamp`

## Correctness Properties

*A property is a characteristic or behavior that should hold true across all valid executions of a system — essentially, a formal statement about what the system should do. Properties serve as the bridge between human-readable specifications and machine-verifiable correctness guarantees.*

### Property 1: Claim model serialization round-trip

*For any* valid Claim object, serializing it to JSON (via `model_dump_json()`) and then deserializing back to a Claim object (via `model_validate_json()`) SHALL produce an object equivalent to the original.

**Validates: Requirements 15.9**

### Property 2: Date normalization round-trip

*For any* valid ISO 8601 date string, normalizing it then formatting it then normalizing again SHALL produce the same result as a single normalization (idempotence).

**Validates: Requirements 11.2, 11.7**

### Property 3: Currency normalization round-trip

*For any* valid currency string in the standard format ("INR 1,250.00"), parsing then formatting SHALL produce the same string.

**Validates: Requirements 11.3, 11.7**

### Property 4: Phone normalization idempotence

*For any* phone number that has already been normalized (E.164 or 10-digit format), applying normalization again SHALL produce the same output.

**Validates: Requirements 11.4, 11.7**

### Property 5: Whitespace normalization idempotence

*For any* string, applying whitespace normalization twice SHALL produce the same result as applying it once.

**Validates: Requirements 11.1**

### Property 6: Claim validation status is determined by score and mandatory fields

*For any* Claim with computed field scores, the validation status SHALL be "valid" when all mandatory fields are present and overall_score > 0.7, "invalid" when any mandatory field is missing or overall_score < 0.4, and "pending" otherwise.

**Validates: Requirements 15.3, 15.4, 15.5**

### Property 7: Overall score is bounded by field scores

*For any* set of field scores, the computed overall_score SHALL be between 0.0 and 1.0, and SHALL equal the weighted average of field scores with mandatory fields weighted at 2x.

**Validates: Requirements 15.2**

### Property 8: Merge conflict resolution respects authority hierarchy

*For any* set of extractions from multiple documents containing the same field with equal confidence scores, the merged result SHALL prefer the value from the document type with higher authority (claim_form > discharge_summary > bill > prescription > medical_report).

**Validates: Requirements 14.3**

### Property 9: Merge identifies all missing fields

*For any* set of extraction results, the merger's `missing_fields` output SHALL contain exactly those mandatory Claim fields that appear in none of the extraction results.

**Validates: Requirements 14.5**

### Property 10: Quality classification consistency

*For any* page image, if DPI >= 200 AND blur_score < threshold AND noise_level < threshold AND skew_angle < 5 AND contrast_ratio > minimum, the quality classification SHALL be "good"; otherwise it SHALL be "poor" or "unreadable".

**Validates: Requirements 8.2, 8.3, 8.4**

### Property 11: Pydantic model validation rejects invalid data

*For any* data dict that violates the Claim field constraints (e.g., claim_id exceeds 64 chars, currency not 3 chars, amount below 0.01, invalid processing_status), instantiating a Claim SHALL raise a ValidationError.

**Validates: Requirements 3.10**

### Property 12: Pagination invariants

*For any* page number and page size where claims exist in the collection, the returned list length SHALL be at most page_size, and the total across all pages SHALL equal the total claim count.

**Validates: Requirements 16.2**

## Error Handling

### Strategy

Error handling follows a layered approach:

1. **Input Validation Layer** (API routes): Pydantic validation for request bodies, file type/size checks at upload. Returns 4xx HTTP errors immediately.

2. **Pipeline Error Layer** (orchestrator): Each pipeline step is wrapped in try/except. On failure:
   - The claim `processing_status` is set to "error"
   - An AuditLog entry is created with `error_reason`
   - The pipeline stops processing for that claim
   - Other claims in the same batch continue independently

3. **External Service Layer** (Textract, SLM):
   - Textract: Retry up to 3 times with exponential backoff (1s, 2s, 4s). On total failure, mark pages as "ocr_failed".
   - SLM: Retry with simplified prompt up to 2 times. On total failure, mark extraction as "partial".

4. **Database Layer** (Motor):
   - Connection failures surface through the `/health` endpoint (HTTP 503)
   - Write failures during pipeline execution trigger the pipeline error handler
   - Server selection timeout: 5 seconds

### Error Response Format

```json
{
  "detail": "Human-readable error message",
  "error_code": "UPLOAD_INVALID_TYPE",
  "claim_id": "CLM-...",
  "step": "upload"
}
```

### Specific Error Scenarios

| Scenario | HTTP Code | Handling |
|----------|-----------|----------|
| Non-PDF upload | 400 | Reject immediately with message |
| File too large (>50MB) | 413 | Reject immediately with size limit info |
| MongoDB unavailable | 503 | Health returns error; pipeline operations fail gracefully |
| Textract API failure (all retries) | — | Mark page as "ocr_failed", continue with other pages |
| SLM parse failure (all retries) | — | Mark extraction as "partial", merge available data |
| Page unreadable | — | Mark as "unreadable" in quality check, skip in pipeline |
| Claim not found | 404 | Return error for GET by ID |
| Missing env var | Startup crash | Raise on app startup with clear message about which var |

## Testing Strategy

### Unit Tests

Unit tests cover individual functions with concrete examples:
- Pydantic model validation (valid and invalid data)
- Date/currency/phone normalization with known inputs
- Quality classification with specific metric combinations
- Merge conflict resolution with specific document type pairs
- Score computation with known field score sets
- API route handlers with mocked dependencies

### Property-Based Tests

Property-based tests use **Hypothesis** (Python) with minimum 100 iterations per property:

- **Claim serialization round-trip** (Property 1): Generate random valid Claim instances, verify JSON round-trip
- **Date normalization round-trip** (Properties 2): Generate random valid dates in various formats
- **Currency normalization round-trip** (Property 3): Generate random valid currency strings
- **Phone normalization idempotence** (Property 4): Generate random normalized phone numbers
- **Whitespace normalization idempotence** (Property 5): Generate random strings
- **Validation status determination** (Property 6): Generate random field score combinations
- **Overall score computation** (Property 7): Generate random field score dicts
- **Merge authority hierarchy** (Property 8): Generate extraction pairs with equal confidence and different document types
- **Missing fields detection** (Property 9): Generate random extraction result sets
- **Quality classification** (Property 10): Generate random quality metric tuples
- **Model validation rejection** (Property 11): Generate data dicts with constraint violations
- **Pagination invariants** (Property 12): Generate random page/page_size combinations

Each property test is tagged with:
```python
# Feature: insurance-claim-processor, Property {N}: {property_text}
```

### Integration Tests

Integration tests verify external service interactions with 1-3 representative examples:
- Amazon Textract submission and response parsing (mocked boto3)
- SLM inference via Ollama/vLLM HTTP API (mocked httpx)
- MongoDB CRUD operations (test database instance)
- Full pipeline end-to-end with a sample PDF

### Frontend Tests

- Component rendering tests with React Testing Library
- API service mock tests
- Upload flow integration test
- Status polling behavior test
