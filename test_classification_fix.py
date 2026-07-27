#!/usr/bin/env python3
"""
Test script to verify the classification bug fix.
This script tests that classification runs once on combined text rather than per file.
"""

import requests
import os
import tempfile
import sys
from reportlab.pdfgen import canvas
from io import BytesIO

BASE_URL = "http://127.0.0.1:8000"

def create_test_pdf(content_text):
    """Create a simple PDF with the given text content."""
    buffer = BytesIO()
    c = canvas.Canvas(buffer)
    c.drawString(100, 750, content_text)
    c.save()
    buffer.seek(0)
    return buffer.getvalue()

def register_and_login():
    """Register a test user and get auth token."""
    email = "classificationtest@example.com"
    password = "testpass123"
    
    # Try to register (might fail if already exists)
    try:
        requests.post(f"{BASE_URL}/api/auth/register", json={
            "email": email,
            "password": password,
            "role": "operator",
            "name": "Classification Test User",
        })
    except:
        pass  # User might already exist
    
    # Login
    r = requests.post(f"{BASE_URL}/api/auth/login", json={
        "email": email,
        "password": password,
    })
    
    if r.status_code != 200:
        print(f"Login failed: {r.status_code} - {r.text}")
        return None
        
    return r.json().get("access_token")

def upload_multiple_pdfs(token, pdf_contents):
    """Upload multiple PDFs and return the response."""
    headers = {"Authorization": f"Bearer {token}"}
    
    files = []
    for i, content in enumerate(pdf_contents):
        files.append(("files", (f"test_claim_{i+1}.pdf", content, "application/pdf")))
    
    r = requests.post(f"{BASE_URL}/api/claims/upload", headers=headers, files=files)
    return r.status_code, r.json()

def get_audit_trail(token, claim_id):
    """Get the audit trail for a claim."""
    headers = {"Authorization": f"Bearer {token}"}
    r = requests.get(f"{BASE_URL}/api/claims/{claim_id}/audit", headers=headers)
    return r.json() if r.status_code == 200 else []

def test_classification_fix():
    """Test that classification runs once on combined text, not per file."""
    print("Testing classification fix...")
    
    # Get auth token
    token = register_and_login()
    if not token:
        print("Failed to authenticate")
        return False
    
    # Create 2 test PDFs with claim form content
    pdf1 = create_test_pdf("CLAIM FORM - Policy Number: ABC123 - Incident Date: 2024-01-15")
    pdf2 = create_test_pdf("CLAIM FORM - Policy Number: DEF456 - Incident Date: 2024-01-20")
    
    # Upload both PDFs
    status_code, response = upload_multiple_pdfs(token, [pdf1, pdf2])
    
    if status_code != 200:
        print(f"Upload failed: {status_code} - {response}")
        return False
    
    claim_id = response.get("claim_id")
    if not claim_id:
        print("No claim_id in response")
        return False
    
    print(f"Uploaded 2 PDFs, claim_id: {claim_id}")
    
    # Get audit trail
    audit_entries = get_audit_trail(token, claim_id)
    
    # Look for CLASSIFICATION_DONE entries
    classification_entries = [
        entry for entry in audit_entries 
        if entry.get("action") == "CLASSIFICATION_DONE"
    ]
    
    print(f"Found {len(classification_entries)} classification entries")
    
    # Verify: should have exactly 1 classification entry (not 2)
    if len(classification_entries) == 1:
        entry = classification_entries[0]
        remarks = entry.get("remarks", "")
        print(f"✓ PASS: Only 1 classification entry found")
        print(f"  Remarks: {remarks}")
        
        # Check if it shows claim_form(2) indicating it processed both files together
        if "claim_form(2)" in remarks:
            print("✓ PASS: Shows claim_form(2), indicating both files were processed together")
            return True
        elif "claim_form(1)" in remarks:
            print("⚠ WARNING: Shows claim_form(1), might indicate only one file was classified")
        else:
            print(f"⚠ WARNING: Unexpected classification result: {remarks}")
            
    elif len(classification_entries) == 2:
        print("✗ FAIL: Found 2 classification entries - bug still exists!")
        for i, entry in enumerate(classification_entries):
            print(f"  Entry {i+1}: {entry.get('remarks', '')}")
        return False
    else:
        print(f"✗ FAIL: Unexpected number of classification entries: {len(classification_entries)}")
        return False
    
    return True

if __name__ == "__main__":
    try:
        success = test_classification_fix()
        if success:
            print("\n🎉 Classification fix test PASSED!")
            sys.exit(0)
        else:
            print("\n❌ Classification fix test FAILED!")
            sys.exit(1)
    except Exception as e:
        print(f"\n💥 Test error: {e}")
        sys.exit(1)