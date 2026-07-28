# Hugging Face Transformers Migration

## Overview

The extraction system has been migrated from Ollama to Hugging Face Transformers for better performance, reliability, and offline capabilities.

## 🔄 Changes Made

### 1. **Replaced `app/pipeline/extraction.py`**
- **Before**: Used Ollama API calls via HTTP requests
- **After**: Direct model inference using Hugging Face Transformers
- **Model**: Microsoft Phi-3-mini-4k-instruct (4B parameter model)
- **Benefits**:
  - No external API dependencies
  - Faster inference (no network overhead)
  - Better error handling and retry logic
  - Automatic GPU/CPU fallback

### 2. **Updated Dependencies in `requirements.txt`**
Added:
```
transformers
torch
accelerate
```

### 3. **Updated `.env` Configuration**
```bash
# Old (Ollama)
SLM_MODEL_NAME = llama3.2:3b
SLM_ENDPOINT = http://localhost:11434

# New (Hugging Face)
SLM_MODEL_NAME = microsoft/Phi-3-mini-4k-instruct
# Note: SLM_ENDPOINT is no longer used
```

## 🚀 New Features

### **Automatic Model Loading**
- Model and tokenizer are loaded once at startup
- Global caching prevents repeated loading
- Automatic device detection (GPU/CPU)

### **Enhanced JSON Parsing**
- Primary extraction attempt with structured prompting
- Automatic retry with stricter instructions on JSON parse failure
- Better error reporting and debugging

### **Smart Device Management**
- Automatic GPU detection and usage
- Graceful CPU fallback
- Float16 precision on GPU, Float32 on CPU

### **Improved Chat Template Support**
- Uses model-specific chat templates
- Proper system/user role separation
- Optimized tokenization and generation parameters

## 📋 Usage

### **Basic Extraction**
```python
from app.pipeline.extraction import extract_document

# Extract from claim form
result = extract_document("claim_form", document_text)

# Extract from medical bill
result = extract_document("bill", document_text)

# Extract from discharge summary
result = extract_document("discharge_summary", document_text)
```

### **Supported Document Types**
1. **`claim_form`** - Insurance claim forms
2. **`bill`** - Medical bills with itemized charges
3. **`discharge_summary`** - Hospital discharge summaries
4. **`prescription`** - Prescription medications
5. **`medical_report`** - Medical test reports

### **Error Handling**
```python
result = extract_document("claim_form", text)

if "error" in result:
    print(f"Extraction failed: {result['error']}")
else:
    # Process successful extraction
    patient_name = result.get("patient", {}).get("name", "")
```

## 🔧 Configuration Options

### **Model Selection**
Change the model in `.env`:
```bash
# Options include:
SLM_MODEL_NAME = microsoft/Phi-3-mini-4k-instruct  # Default: 4B params
SLM_MODEL_NAME = microsoft/Phi-3.5-mini-instruct   # Alternative: 3.8B params
SLM_MODEL_NAME = microsoft/DialoGPT-small          # Testing: 117M params
```

### **Performance Tuning**
Modify generation parameters in `extraction.py`:
```python
outputs = model.generate(
    **inputs,
    max_new_tokens=512,        # Max response length
    temperature=0.1,           # Lower = more deterministic
    do_sample=True,            # Enable sampling
    pad_token_id=tokenizer.eos_token_id
)
```

## 🧪 Testing

### **Basic System Check**
```bash
python test_hf_extraction_simple.py
```

### **Full Functionality Test**
```bash
python test_hf_extraction.py
```
*Note: First run will download the model (~2-7GB depending on model choice)*

## 📊 Performance Comparison

| Aspect | Ollama (Old) | Hugging Face (New) |
|--------|--------------|-------------------|
| **Startup** | Fast (external service) | Slower (model loading) |
| **Runtime** | Network overhead | Direct inference |
| **Reliability** | Depends on service | Self-contained |
| **Offline** | Requires Ollama running | Fully offline |
| **GPU Usage** | Ollama manages | Direct PyTorch control |
| **Memory** | External | In-process |
| **Error Handling** | HTTP error codes | Python exceptions |

## 🔍 Debugging

### **Model Loading Issues**
```python
# Check if model loads successfully
from app.pipeline.extraction import _load_model
try:
    model, tokenizer = _load_model()
    print("✅ Model loaded successfully")
except Exception as e:
    print(f"❌ Model loading failed: {e}")
```

### **CUDA/GPU Issues**
```python
import torch
print(f"CUDA available: {torch.cuda.is_available()}")
print(f"Device count: {torch.cuda.device_count()}")
```

### **Memory Issues**
If you encounter OOM (Out of Memory) errors:
1. Use a smaller model (DialoGPT-small)
2. Reduce `max_new_tokens` parameter
3. Force CPU usage by setting `device_map="cpu"`

## 🚨 Migration Notes

### **Breaking Changes**
- `SLM_ENDPOINT` environment variable is no longer used
- First startup will be slower due to model download
- Memory usage will be higher (model loaded in-process)

### **Backwards Compatibility**
- All function signatures remain the same
- Return value formats are unchanged
- Document type support is identical

### **Rollback Plan**
If needed, restore the original `extraction.py` from git history and revert `.env` changes.

## 🛠️ Troubleshooting

### **Common Issues**

1. **Model Download Timeout**
   ```bash
   # Pre-download the model
   python -c "from transformers import AutoTokenizer; AutoTokenizer.from_pretrained('microsoft/Phi-3-mini-4k-instruct')"
   ```

2. **Import Errors**
   ```bash
   pip install transformers torch accelerate
   ```

3. **JSON Parsing Failures**
   - The system automatically retries with stricter prompts
   - Check debug output for model responses
   - Consider using a different model if persistent

4. **Performance Issues**
   - Ensure GPU is available for faster inference
   - Consider smaller models for resource-constrained environments
   - Monitor memory usage during operation

## 📈 Next Steps

1. **Monitor Performance** - Compare extraction quality with previous Ollama results
2. **Fine-tuning** - Consider fine-tuning the model on domain-specific data
3. **Model Optimization** - Explore quantization for reduced memory usage
4. **Batch Processing** - Implement batch extraction for multiple documents

---

## ✅ Migration Complete

The system is now running on Hugging Face Transformers with:
- ✅ Direct model inference (no external API)
- ✅ Automatic GPU/CPU detection
- ✅ Enhanced error handling
- ✅ Improved JSON parsing reliability
- ✅ Full offline capabilities

The extraction API remains unchanged, ensuring seamless integration with existing code.