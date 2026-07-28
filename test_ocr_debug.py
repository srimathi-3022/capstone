#!/usr/bin/env python3
"""
Test script to verify OCR debug logging with multi-page processing
"""

import os
import sys
import glob
from app.pipeline.ocr import run_ocr

def test_ocr_debug():
    """Test OCR function with debug logging"""
    
    # Look for multi-page PDFs in tmp directory
    pdf_patterns = [
        "tmp/claims_processing/*/full_claim_bundle_test.pdf",
        "sample_claim.pdf"
    ]
    
    test_pdf = None
    for pattern in pdf_patterns:
        matches = glob.glob(pattern)
        if matches:
            test_pdf = matches[0]
            break
    
    if not test_pdf:
        print("Error: No test PDF found")
        return
    
    print("=" * 60)
    print("TESTING OCR DEBUG LOGGING")
    print(f"Using PDF: {test_pdf}")
    print("=" * 60)
    
    try:
        # Run OCR with debug logging
        result = run_ocr(test_pdf)
        
        print("\n" + "=" * 60)
        print("OCR RESULTS SUMMARY")
        print("=" * 60)
        print(f"Total text length: {len(result)} characters")
        print(f"Number of page breaks: {result.count('--- PAGE BREAK ---')}")
        print(f"Number of pages processed: {result.count('--- PAGE BREAK ---') + 1}")
        
        # Show first 300 chars of result
        print("\nFirst 300 characters of extracted text:")
        print("-" * 50)
        print(result[:300])
        print("-" * 50)
        
        # Show page break locations
        if '--- PAGE BREAK ---' in result:
            print("\nPage break analysis:")
            parts = result.split('--- PAGE BREAK ---')
            for i, part in enumerate(parts):
                print(f"Page {i+1}: {len(part)} characters")
                if part.strip():
                    print(f"  Preview: {part.strip()[:100]}...")
        else:
            print("\n⚠️  No page breaks found - document may be single page")
        
        print("\n✅ OCR test completed successfully!")
        
    except Exception as e:
        print(f"\n❌ OCR test failed: {str(e)}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    test_ocr_debug()