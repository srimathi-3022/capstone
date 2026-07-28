# Hugging Face Transformers-Based Field Extraction System

## Overview

This system provides comprehensive field extraction for insurance claims processing using Hugging Face Transformers. It automatically extracts structured data from various document types using state-of-the-art language models and merges the information at the patient level.

## Features

###  **Core Capabilities**
- **Multi-document Support**: Handles claim forms, bills, discharge summaries, prescriptions, and medical reports
- **Intelligent Field Extraction**: Uses document-type-specific prompts for optimal extraction accuracy
- **Patient-level Merging**: Automatically consolidates data from multiple documents per patient
- **Evidence Scoring**: Validates extracted fields against source text for accuracy assessment
- **Retry Logic**: Implements fallback mechanisms for improved JSON parsing reliability
- **Offline Operation**: No external API dependencies - runs completely offline
- **GPU Acceleration**: Automatic GPU detection and utilization for faster inference

### 📋 **Supported Document Types**

1. **Claim Forms**
   - Patient information (ID, name, age, gender, contact details)
   - Nominee details (name, relationship, contact information)
   - Policy information (number, provider, type)
   - Hospital details (name, doctor, admission/discharge dates)
   - Diagnosis information
   - Billing amounts

2. **Medical Bills**
   - Itemized charges with descriptions and amounts
   - Total bill amount

3. **Discharge Summaries**
   - Treatment details
   - Condition at discharge
   - Discharging physician
   - Diagnosis information

4. **Prescriptions**
   - Medication lists with name, dosage, frequency, duration

5. **Medical Reports**
   - Test results with reference ranges
   - Clinical impressions

## Configuration

### Environment Variables

Add these to your `.env` file:

```env
# SLM Configuration for Field Extraction (Hugging Face Transformers)
SLM_MODEL_NAME = microsoft/Phi-3-mini-4k-instruct
# Note: SLM_ENDPOINT is no longer used with Hugging Face transformers
```

### Prerequisites

1. **Python Dependencies**: Install required packages:
   ```bash
   pip install transformers torch accelerate
   ```
2. **Model Download**: Model will be automatically downloaded on first use
3. **GPU Support (Optional)**: CUDA-compatible GPU for faster inference

## Usage

### Automatic Integration

The extraction system is automatically integrated into the claims processing pipeline:

1. **Upload Phase**: Claims are uploaded and processed through OCR
2. **Classification**: Documents are classified by type
3. **Patient Grouping**: Documents are grouped by patient
4. **Field Extraction**: Each patient's documents are processed for field extraction
5. **Data Merging**: Extracted fields are merged at the patient level
6. **Database Update**: Claims are updated with structured data

### Manual Usage

```python
from app.pipeline.extraction import extract_document, merge_patient_extraction

# Extract from a single document
extracted_data = extract_document("claim_form", document_text)

# Merge data from multiple documents for one patient
patient_documents = [
    {"document_type": "claim_form", "text": "..."},
    {"document_type": "bill", "text": "..."}
]
merged_claim, extraction_count, empty_count = merge_patient_extraction(patient_documents)
```

## Data Structure

### Extracted Fields Structure

```json
{
  "patient": {
    "patientId": "string",
    "name": "string", 
    "age": "string",
    "gender": "string",
    "phone": "string",
    "address": "string"
  },
  "nominee": {
    "name": "string",
    "relationship": "string",
    "age": "string", 
    "phone": "string",
    "address": "string"
  },
  "policy": {
    "policyNumber": "string",
    "provider": "string",
    "policyType": "string"
  },
  "hospital": {
    "hospitalName": "string",
    "doctorName": "string",
    "admissionDate": "string",
    "dischargeDate": "string"
  },
  "diagnosis": {
    "primaryDiagnosis": "string",
    "secondaryDiagnosis": "string"
  },
  "billing": {
    "billAmount": "string",
    "claimAmount": "string",
    "itemizedCharges": [
      {"description": "string", "amount": "string"}
    ]
  },
  "treatment": {
    "treatmentGiven": "string",
    "conditionAtDischarge": "string",
    "dischargingPhysician": "string"
  },
  "medications": [
    {
      "name": "string",
      "dosage": "string", 
      "frequency": "string",
      "duration": "string"
    }
  ],
  "testResults": [
    {
      "testName": "string",
      "result": "string",
      "referenceRange": "string"
    }
  ],
  "impression": "string",
  "validation": {
    "fieldScores": {"field_name": 0.95},
    "overallScore": 0.87
  }
}
```

### Validation Scores

The system provides validation scores for each extracted field:

- **Field Scores**: Individual confidence scores (0.0 to 1.0) for each extracted field
- **Overall Score**: Aggregate validation score across all extracted fields
- **Evidence Scoring**: Measures how well extracted values are supported by source text

## API Integration

The extraction system integrates seamlessly with the existing claims API:

### Audit Trail

Each extraction operation is logged with:
- **Action**: `EXTRACTION_DONE`
- **Metrics**: Number of fields extracted, empty fields, overall validation score
- **Timestamp**: When extraction completed

### Database Updates

Extracted fields are automatically saved to the claims database with:
- Patient information
- Medical details
- Billing data
- Validation scores

## Error Handling

### Robust Error Management

1. **Model Loading**: Graceful handling of model download and loading issues
2. **JSON Parsing**: Retry logic with stricter prompts for malformed responses
3. **Missing Fields**: Empty string defaults prevent processing failures
4. **Device Management**: Automatic GPU/CPU fallback for compatibility

### Fallback Mechanisms

- **Retry Logic**: Automatic retry with adjusted parameters for failed JSON parsing
- **Error Logging**: Detailed error information for debugging
- **Device Fallback**: Automatic CPU usage if GPU is unavailable
- **Graceful Degradation**: System continues processing even if extraction fails

## Performance Considerations

### Optimization Features

- **Document-Specific Prompts**: Tailored extraction prompts improve accuracy and speed
- **Batch Processing**: Patient-level merging reduces computational overhead
- **Model Caching**: Model loaded once at startup for efficiency
- **GPU Acceleration**: Automatic CUDA utilization when available
- **Memory Management**: Float16 precision on GPU, Float32 on CPU

### Monitoring

Monitor extraction performance through:
- Audit logs with timing information
- Validation scores for accuracy assessment
- Field extraction counts for completeness metrics
- GPU/CPU utilization metrics

## Testing

### System Check

Run the basic system check:

```bash
python test_hf_extraction_simple.py
```

This verifies:
- PyTorch installation and CUDA availability
- Transformers library installation
- Extraction module import and functionality

### Integration Testing

Test with the existing claims processing pipeline:

```bash
python test_extraction_demo.py  # If available
```

### Unit Testing

Test individual components:

```python
# Test document extraction
result = extract_document("claim_form", sample_text)

# Test evidence scoring
scores = score_field_evidence(extracted_data, source_text)

# Test patient merging
merged_data, count, empty = merge_patient_extraction(documents)
```

## Troubleshooting

### Common Issues

1. **Model Download Issues**: 
   - Ensure stable internet connection
   - Check available disk space (models can be 2-7GB)
   - Verify Hugging Face Hub access

2. **Memory Issues**:
   - Use smaller models (e.g., microsoft/DialoGPT-small)
   - Reduce max_new_tokens parameter
   - Force CPU usage if GPU memory is insufficient

3. **JSON Parsing Errors**: 
   - The system automatically retries with stricter prompts
   - Check debug output for model responses
   - Consider adjusting temperature parameters

4. **Import Errors**: 
   - Verify all dependencies are installed: `pip install transformers torch accelerate`
   - Check Python version compatibility

### Debug Tips

- Check audit logs for extraction status and scores
- Monitor console output for model loading and inference details
- Use validation scores to identify low-confidence extractions
- Test with smaller models first for system verification

## Migration from Ollama

If migrating from the previous Ollama-based system:

1. **No API Changes**: All function signatures remain identical
2. **Configuration Update**: Update `.env` with new model name
3. **Dependencies**: Install new Python packages
4. **First Run**: Allow extra time for model download
5. **Performance**: Expect similar or better extraction quality

See `HF_TRANSFORMERS_MIGRATION.md` for detailed migration information.

## Future Enhancements

### Planned Features

- **Model Quantization**: Reduced memory usage through model compression
- **Fine-tuning Support**: Domain-specific model training for improved accuracy
- **Batch Inference**: Process multiple documents simultaneously
- **Custom Model Support**: Easy integration of custom trained models
- **Multi-language Support**: Support for non-English documents

### Integration Opportunities

- **External Validation**: Cross-reference extracted data with insurance databases
- **Active Learning**: Improve model performance based on validation feedback
- **Workflow Integration**: Connect with claim approval and processing workflows
- **Real-time Processing**: Streaming inference for large document batches