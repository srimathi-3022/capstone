from pydantic import BaseModel
from typing import Optional


class AuditLog(BaseModel):
    claimId: str
    action: str
    actorType: str
    performedBy: str
    timestamp: Optional[str] = None
    remarks: Optional[str] = None
    oldValue: Optional[str] = None
    newValue: Optional[str] = None
