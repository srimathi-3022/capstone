from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas
from reportlab.lib.units import inch
from datetime import datetime, timedelta

def create_sample_claim_pdf(filename="sample_claim.pdf"):
    c = canvas.Canvas(filename, pagesize=letter)
    width, height = letter
    
    # Title
    c.setFont("Helvetica-Bold", 20)
    c.drawString(50, height - 50, "HEALTH INSURANCE CLAIM FORM")
    
    # Form content
    c.setFont("Helvetica", 12)
    y = height - 100
    
    # Patient Information
    c.setFont("Helvetica-Bold", 14)
    c.drawString(50, y, "PATIENT INFORMATION")
    y -= 30
    
    c.setFont("Helvetica", 11)
    c.drawString(50, y, "Patient Name: John Doe")
    y -= 20
    c.drawString(50, y, "Policy Number: POL12345")
    y -= 20
    c.drawString(50, y, "Date of Birth: 1985-05-15")
    y -= 20
    c.drawString(50, y, "Contact: +91-9876543210")
    y -= 20
    c.drawString(50, y, "Address: 123 Main Street, Chennai, Tamil Nadu, 600001")
    y -= 40
    
    # Nominee Information
    c.setFont("Helvetica-Bold", 14)
    c.drawString(50, y, "NOMINEE INFORMATION")
    y -= 30
    
    c.setFont("Helvetica", 11)
    c.drawString(50, y, "Nominee Name: Jane Doe")
    y -= 20
    c.drawString(50, y, "Relationship: Spouse")
    y -= 20
    c.drawString(50, y, "Age: 32")
    y -= 20
    c.drawString(50, y, "Phone: +91-9876543211")
    y -= 20
    c.drawString(50, y, "Address: 123 Main Street, Chennai, Tamil Nadu, 600001")
    y -= 40
    
    # Hospital Information
    c.setFont("Helvetica-Bold", 14)
    c.drawString(50, y, "HOSPITAL INFORMATION")
    y -= 30
    
    c.setFont("Helvetica", 11)
    c.drawString(50, y, "Hospital Name: Apollo Hospital")
    y -= 20
    c.drawString(50, y, "Doctor Name: Dr. Rajesh Kumar")
    y -= 20
    c.drawString(50, y, "Admission Date: 2024-07-20")
    y -= 20
    c.drawString(50, y, "Discharge Date: 2024-07-25")
    y -= 40
    
    # Diagnosis and Billing
    c.setFont("Helvetica-Bold", 14)
    c.drawString(50, y, "DIAGNOSIS AND BILLING")
    y -= 30
    
    c.setFont("Helvetica", 11)
    c.drawString(50, y, "Primary Diagnosis: Acute Appendicitis")
    y -= 20
    c.drawString(50, y, "Secondary Diagnosis: Post-operative recovery")
    y -= 20
    c.drawString(50, y, "Total Bill Amount: INR 75,000")
    y -= 20
    c.drawString(50, y, "Claim Amount: INR 70,000")
    y -= 40
    
    # Policy Information
    c.setFont("Helvetica-Bold", 14)
    c.drawString(50, y, "POLICY INFORMATION")
    y -= 30
    
    c.setFont("Helvetica", 11)
    c.drawString(50, y, "Insurance Provider: Star Health Insurance")
    y -= 20
    c.drawString(50, y, "Policy Type: Individual Health Plan")
    y -= 20
    c.drawString(50, y, "Coverage: INR 5,00,000")
    y -= 40
    
    # Signature
    c.setFont("Helvetica", 10)
    c.drawString(50, y, "Patient Signature: ____________________    Date: " + datetime.now().strftime("%Y-%m-%d"))
    
    c.save()
    print(f"Sample PDF created: {filename}")

if __name__ == "__main__":
    create_sample_claim_pdf()