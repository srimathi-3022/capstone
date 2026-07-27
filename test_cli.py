import requests
import sys
import os

BASE_URL = "http://127.0.0.1:8000"

def register(email, password, role="operator", name="Test User"):
    r = requests.post(f"{BASE_URL}/api/auth/register", json={
        "email": email,
        "password": password,
        "role": role,
        "name": name,
    })
    print(f"[REGISTER] {r.status_code} - {r.json()}")
    return r.json()

def login(email, password):
    r = requests.post(f"{BASE_URL}/api/auth/login", json={
        "email": email,
        "password": password,
    })
    print(f"[LOGIN] {r.status_code} - {r.json()}")
    return r.json()

def upload_pdf(token, pdf_path):
    headers = {"Authorization": f"Bearer {token}"}
    with open(pdf_path, "rb") as f:
        files = {"files": (os.path.basename(pdf_path), f, "application/pdf")}
        r = requests.post(f"{BASE_URL}/api/claims/upload", headers=headers, files=files)
    print(f"[UPLOAD] {r.status_code} - {r.json()}")
    return r.json()

def list_claims(token):
    headers = {"Authorization": f"Bearer {token}"}
    r = requests.get(f"{BASE_URL}/api/claims", headers=headers)
    print(f"[LIST CLAIMS] {r.status_code} - {r.json()}")
    return r.json()

def get_claim(token, claim_id):
    headers = {"Authorization": f"Bearer {token}"}
    r = requests.get(f"{BASE_URL}/api/claims/{claim_id}", headers=headers)
    print(f"[GET CLAIM] {r.status_code} - {r.json()}")
    return r.json()

def get_status(token, claim_id):
    headers = {"Authorization": f"Bearer {token}"}
    r = requests.get(f"{BASE_URL}/api/claims/{claim_id}/status", headers=headers)
    print(f"[STATUS] {r.status_code} - {r.json()}")
    return r.json()

def get_audit(token, claim_id):
    headers = {"Authorization": f"Bearer {token}"}
    r = requests.get(f"{BASE_URL}/api/claims/{claim_id}/audit", headers=headers)
    print(f"[AUDIT] {r.status_code}")
    for entry in r.json():
        print(f"  - {entry['action']} | {entry['actorType']} | {entry.get('remarks', '')[:80]}")
    return r.json()

def run_full_test(pdf_path):
    print("=" * 60)
    print("INSURANCE CLAIM PROCESSOR - FULL CLI TEST")
    print("=" * 60)

    email = "testuser@example.com"
    password = "testpass123"

    print("\n--- Step 1: Register ---")
    register(email, password, "operator", "Test Operator")

    print("\n--- Step 2: Login ---")
    login_resp = login(email, password)
    token = login_resp.get("access_token")
    if not token:
        print("LOGIN FAILED. Exiting.")
        return

    print("\n--- Step 3: Upload PDF ---")
    upload_resp = upload_pdf(token, pdf_path)
    claim_id = upload_resp.get("claim_id")
    if not claim_id:
        print("UPLOAD FAILED. Exiting.")
        return

    print(f"\n--- Step 4: Get Claim Status ({claim_id}) ---")
    get_status(token, claim_id)

    print(f"\n--- Step 5: Get Full Claim ({claim_id}) ---")
    get_claim(token, claim_id)

    print(f"\n--- Step 6: Get Audit Trail ({claim_id}) ---")
    get_audit(token, claim_id)

    print(f"\n--- Step 7: List All Claims ---")
    list_claims(token)

    print("\n" + "=" * 60)
    print("TEST COMPLETE")
    print("=" * 60)


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python test_cli.py <path-to-pdf>")
        print("Example: python test_cli.py sample_claim.pdf")
        sys.exit(1)

    pdf_path = sys.argv[1]
    if not os.path.exists(pdf_path):
        print(f"File not found: {pdf_path}")
        sys.exit(1)

    run_full_test(pdf_path)
