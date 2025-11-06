from pydantic import BaseModel
from typing import Optional

class CMSPermissionBase(BaseModel):
    code: str
    description: Optional[str] = None

class CMSPermissionCreate(CMSPermissionBase):
    pass

class CMSPermissionResponse(CMSPermissionBase):
    id: int

    class Config:
        orm_mode = True
