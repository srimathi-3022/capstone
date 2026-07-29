from pydantic import BaseModel
from typing import Optional, List, Dict, Any


PROCESSING = "Processing"
COMPLETED = "Completed"
FAILED = "Failed"
UNDER_REVIEW = "Under Review"


class Patient(BaseModel):
    patientId: Optional[str] = None
    name: Optional[str] = None
    age: Optional[str] = None
    gender: Optional[str] = None
    phone: Optional[str] = None
    address: Optional[str] = None


class Nominee(BaseModel):
    name: Optional[str] = None
    relationship: Optional[str] = None
    age: Optional[str] = None
    phone: Optional[str] = None
    address: Optional[str] = None


class Policy(BaseModel):
    policyNumber: Optional[str] = None
    provider: Optional[str] = None
    policyType: Optional[str] = None


class Hospital(BaseModel):
    hospitalName: Optional[str] = None
    doctorName: Optional[str] = None
    admissionDate: Optional[str] = None
    dischargeDate: Optional[str] = None


class Diagnosis(BaseModel):
    primaryDiagnosis: Optional[str] = None
    secondaryDiagnosis: Optional[str] = None


class ItemizedCharge(BaseModel):
    description: Optional[str] = None
    amount: Optional[str] = None


class Billing(BaseModel):
    billAmount: Optional[str] = None
    claimAmount: Optional[str] = None
    itemizedCharges: Optional[List[ItemizedCharge]] = None


class Treatment(BaseModel):
    treatmentGiven: Optional[str] = None
    conditionAtDischarge: Optional[str] = None
    dischargingPhysician: Optional[str] = None


class Medication(BaseModel):
    name: Optional[str] = None
    dosage: Optional[str] = None
    frequency: Optional[str] = None
    duration: Optional[str] = None


class TestResult(BaseModel):
    testName: Optional[str] = None
    result: Optional[str] = None
    referenceRange: Optional[str] = None


class Validation(BaseModel):
    status: Optional[str] = None
    missingFields: Optional[List[str]] = None
    invalidFields: Optional[List[str]] = None
    humanReadableErrors: Optional[List[str]] = None
    missingDocuments: Optional[List[str]] = None
    duplicateClaim: Optional[bool] = None
    fieldScores: Optional[Dict[str, float]] = None
    overallScore: Optional[float] = None


class Claim(BaseModel):
    claimId: str
    processingStatus: Optional[str] = None
    uploadedBy: Optional[str] = None
    ocrText: Optional[str] = None
    patient: Optional[Patient] = None
    nominee: Optional[Nominee] = None
    policy: Optional[Policy] = None
    hospital: Optional[Hospital] = None
    diagnosis: Optional[Diagnosis] = None
    billing: Optional[Billing] = None
    treatment: Optional[Treatment] = None
    medications: Optional[List[Medication]] = None
    testResults: Optional[List[TestResult]] = None
    impression: Optional[str] = None
    validation: Optional[Validation] = None
    createdAt: Optional[str] = None
    updatedAt: Optional[str] = None
