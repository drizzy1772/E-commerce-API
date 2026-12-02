


from datetime import datetime
from typing import Optional
from pydantic import BaseModel, ConfigDict

class CreateVersionRequest(BaseModel):
    prompt_text: str

class EvidenceResponse(BaseModel):
    id: int
    version_id: int
    type: str
    visibility: str
    model_used: str
    url: Optional[str] = None
    caption: Optional[str] = None
    captured_at: Optional[datetime] = None
    created_at: datetime
    model_config = ConfigDict(from_attributes=True, protected_namespaces=())

     