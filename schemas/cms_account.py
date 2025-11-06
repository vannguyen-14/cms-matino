from pydantic import BaseModel, EmailStr, validator
from typing import List, Optional
from datetime import datetime

class CMSLoginRequest(BaseModel):
    username: str
    password: str

class CMSLoginResponse(BaseModel):
    id: int
    username: str
    email: str
    display_name: str
    permissions: List[str]

class CMSAccountBase(BaseModel):
    username: str
    email: str
    display_name: str
    permissions: List[str]

class CMSAccountCreate(BaseModel):
    username: str
    email: EmailStr
    password: str
    display_name: str
    permissions: List[str] = []
    
    @validator('username')
    def username_valid(cls, v):
        if len(v) < 3:
            raise ValueError('Username must be at least 3 characters')
        if not v.replace('_', '').isalnum():
            raise ValueError('Username can only contain letters, numbers and underscores')
        return v
    
    @validator('password')
    def password_valid(cls, v):
        if len(v) < 6:
            raise ValueError('Password must be at least 6 characters')
        return v

class CMSAccountUpdate(BaseModel):
    email: Optional[EmailStr] = None
    display_name: Optional[str] = None
    password: Optional[str] = None
    permissions: Optional[List[str]] = None
    
    @validator('password')
    def password_valid(cls, v):
        if v and len(v) < 6:
            raise ValueError('Password must be at least 6 characters')
        return v

class CMSAccountList(BaseModel):
    id: int
    username: str
    email: str
    display_name: str
    permissions: List[str]
    created_at: datetime
    
    class Config:
        from_attributes = True