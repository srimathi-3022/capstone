# OCR Debug Logging Guide

## Overview
Debug logging has been added to the OCR function (`app/pipeline/ocr.py`) to help verify multi-page processing is working correctly.

## Debug Information Provided

The debug logging shows:
1. **File validation** - file existence and size
2. **PDF metadata** - format, total pages, creation info
3. **Per-page processing** - image size, text extraction results
4. **Final results** - total text length, page break count

## Toggling Debug Mode

To **enable** debug logging (default):
```python
DEBUG_OCR = True
```

To **disable** debug logging:
```python
DEBUG_OCR = False
```

Edit the `DEBUG_OCR` variable at the top of `app/pipeline/ocr.py`.

## Sample Debug Output

```
[OCR DEBUG] Starting OCR processing for: full_claim_bundle_test.pdf
[OCR DEBUG] File exists: True
[OCR DEBUG] File size: 295258 bytes
[OCR DEBUG] PDF opened successfully
[OCR DEBUG] Total pages found: 5
[OCR DEBUG] Processing page 1/5
[OCR DEBUG] Page 1 image size: 495445 bytes
[OCR DEBUG] Page 1 extracted 18 lines, 341 chars
[OCR DEBUG] Page 1 preview: HOSPITAL INSURANCE CLAIM FORM...
[OCR DEBUG] Processing page 2/5
...
[OCR DEBUG] Final combined text: 1657 chars
[OCR DEBUG] Page breaks count: 4
```

## Testing Multi-page Processing

Use the test script:
```bash
python test_ocr_debug.py
```

This will:
- Find a suitable test PDF (preferably multi-page)
- Run OCR with debug logging enabled
- Display detailed analysis of results
- Show page-by-page breakdown

## Verification Checklist

✅ **Total pages detected** matches PDF page count  
✅ **Each page processed** individually  
✅ **Text extracted** from all pages (non-zero characters)  
✅ **Page breaks inserted** between pages (count = pages - 1)  
✅ **Final text length** equals sum of all page texts + page breaks  

## Multi-page PDFs Available for Testing

- `tmp/claims_processing/*/full_claim_bundle_test.pdf` (5 pages)
- Individual document PDFs (1 page each):
  - `bill_test.pdf`
  - `discharge_summary_test.pdf`
  - `medical_report_test.pdf`
  - `prescription_test.pdf`

## Common Issues to Watch For

1. **Only processing first page** - check page loop logic
2. **Empty pages** - verify image conversion quality
3. **Missing page breaks** - check text joining logic
4. **Textract API limits** - watch for rate limiting or size limits

## Next Steps

If you're still only seeing page 1 content after adding debug logging:

1. Check the debug output to confirm all pages are being processed
2. Verify each page is extracting non-zero text
3. Confirm page breaks are being added correctly
4. Check if the issue is in OCR processing or downstream components