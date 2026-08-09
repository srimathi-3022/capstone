from pydantic import BaseModel, Field, ConfigDict
from typing import List, Optional


PROCESSING = "Processing"
COMPLETED = "Completed"
FAILED = "Failed"


class Procedure(BaseModel):
    Procedure: Optional[str] = None
    ServFrom: Optional[str] = None
    Thru: Optional[str] = None
    Units: Optional[str] = None
    Amount: Optional[str] = None
    Dx1: Optional[str] = None
    Dx2: Optional[str] = None
    Dx3: Optional[str] = None
    Dx4: Optional[str] = None
    Dx5: Optional[str] = None
    Dx6: Optional[str] = None
    Dx7: Optional[str] = None
    Dx8: Optional[str] = None
    Dx9: Optional[str] = None
    Dx10: Optional[str] = None
    Dx11: Optional[str] = None
    Dx12: Optional[str] = None
    validation: dict = Field(default_factory=dict)


class ClaimDetails(BaseModel):
    model_config = ConfigDict(populate_by_name=True)
    Patient: Optional[str] = None
    Patient_Name: Optional[str] = Field(default=None, alias="Patient Name")
    Doctor: Optional[str] = None
    Facility: Optional[str] = None
    Refer_Dr: Optional[str] = Field(default=None, alias="Refer Dr")
    Page: Optional[int] = None
    Procedures: List[Procedure] = []
    validation: dict = Field(default_factory=dict)


class Claim(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    # Tracking fields
    claimId: str
    processingStatus: Optional[str] = None
    currentStage: Optional[str] = None
    errorMessage: Optional[str] = None
    elapsedTime: Optional[float] = None
    startTime: Optional[float] = None
    uploadedBy: Optional[str] = None
    createdAt: Optional[str] = None
    updatedAt: Optional[str] = None

    # Extraction fields
    claims: list = []
    payer_info: Optional[dict] = None
    grand_totals: Optional[dict] = None
    code_legend: Optional[dict] = None
    entries: Optional[list] = None
    facility: Optional[str] = None
    doctor: Optional[str] = None
    dateRange: Optional[str] = None
    total: Optional[str] = None

