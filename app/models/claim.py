from pydantic import BaseModel
from typing import Optional


PROCESSING = "Processing"
COMPLETED = "Completed"
FAILED = "Failed"
UNDER_REVIEW = "Under Review"


class Patient(BaseModel):
    patientId: Optional[str] = None
    name: Optional[str] = None
    age: Optional[int] = None
    gender: Optional[str] = None
    phone: Optional[str] = None
    address: Optional[str] = None


class Nominee(BaseModel):
    name: Optional[str] = None
    relationship: Optional[str] = None
    age: Optional[int] = None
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


class Billing(BaseModel):
    billAmount: Optional[float] = None
    claimAmount: Optional[float] = None


class Validation(BaseModel):
    status: Optional[str] = None
    missingFields: Optional[list] = None
    missingDocuments: Optional[list] = None
    duplicateClaim: Optional[bool] = None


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
    validation: Optional[Validation] = None
    createdAt: Optional[str] = None
    updatedAt: Optional[str] = None
