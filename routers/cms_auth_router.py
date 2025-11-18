from fastapi import APIRouter, HTTPException, Depends, Header
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from passlib.hash import bcrypt
from database import get_db
from models.cms_account import CMSAccount
from schemas.cms_account import (
    CMSLoginRequest, CMSLoginResponse,
    CMSAccountUpdate, CMSAccountBase,
    CMSAccountCreate, CMSAccountList
)
from models.cms_permission import CMSPermission
from schemas.cms_permission import CMSPermissionCreate, CMSPermissionResponse
from typing import Optional, List
import json
from logging_config import get_module_logger

# Lấy logger riêng cho module này
logger = get_module_logger(__name__)

router = APIRouter(prefix="/cms", tags=["CMS Authentication"])

# ============ PERMISSION DEFINITIONS ============
AVAILABLE_PERMISSIONS = [
    "dashboard",
    "revenue", 
    "user-statements",
    "subscriptions",
    "spin-rewards",
    "prizes",
    "prizes-award",
    "popup-manage",
    "history",
    "cancellations",
    "gameplay-history",
    "shop",
    "admin-management"  # NEW: Permission to manage other accounts
]

# ============ HELPER FUNCTIONS ============
async def get_current_user(authorization: Optional[str] = Header(None), db: AsyncSession = Depends(get_db)):
    """Get current logged in user from session/token"""
    if not authorization:
        raise HTTPException(status_code=401, detail="Not authenticated")
    
    # For simplicity, assuming authorization contains username
    # In production, use JWT tokens
    username = authorization.replace("Bearer ", "")
    
    stmt = select(CMSAccount).where(CMSAccount.username == username)
    result = await db.execute(stmt)
    account = result.scalar_one_or_none()
    
    if not account:
        raise HTTPException(status_code=401, detail="Invalid credentials")
    
    return account

def check_permission(user: CMSAccount, required_permission: str):
    """Check if user has required permission"""
    try:
        permissions = json.loads(user.permissions) if user.permissions else []
    except json.JSONDecodeError:
        permissions = []
    
    if required_permission not in permissions:
        raise HTTPException(
            status_code=403, 
            detail=f"Permission denied. Required: {required_permission}"
        )

# ============ LOGIN ============
@router.post("/login", response_model=CMSLoginResponse)
async def cms_login(payload: CMSLoginRequest, db: AsyncSession = Depends(get_db)):
    """Login endpoint"""
    stmt = select(CMSAccount).where(
        (CMSAccount.username == payload.username) | (CMSAccount.email == payload.username)
    )
    result = await db.execute(stmt)
    account = result.scalar_one_or_none()

    if not account or not bcrypt.verify(payload.password, account.password_hash):
        raise HTTPException(status_code=401, detail="Invalid username or password")

    try:
        permissions = json.loads(account.permissions) if account.permissions else []
    except json.JSONDecodeError:
        permissions = []

    return CMSLoginResponse(
        id=account.id,
        username=account.username,
        email=account.email,
        display_name=account.display_name,
        permissions=permissions
    )

# ============ GET ALL ACCOUNTS (Admin only) ============
@router.get("/accounts", response_model=List[CMSAccountList])
async def get_all_accounts(
    db: AsyncSession = Depends(get_db),
    current_user: CMSAccount = Depends(get_current_user)
):
    """Get all CMS accounts (requires admin-management permission)"""
    check_permission(current_user, "admin-management")
    
    stmt = select(CMSAccount).order_by(CMSAccount.created_at.desc())
    result = await db.execute(stmt)
    accounts = result.scalars().all()
    
    return [
        CMSAccountList(
            id=acc.id,
            username=acc.username,
            email=acc.email,
            display_name=acc.display_name,
            permissions=json.loads(acc.permissions) if acc.permissions else [],
            created_at=acc.created_at
        )
        for acc in accounts
    ]

# ============ GET ACCOUNT BY ID ============
@router.get("/accounts/{account_id}", response_model=CMSAccountList)
async def get_account_by_id(
    account_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: CMSAccount = Depends(get_current_user)
):
    """Get account details by ID"""
    # User can view their own account or admin can view any account
    try:
        permissions = json.loads(current_user.permissions) if current_user.permissions else []
    except json.JSONDecodeError:
        permissions = []
    
    if current_user.id != account_id and "admin-management" not in permissions:
        raise HTTPException(status_code=403, detail="Permission denied")
    
    stmt = select(CMSAccount).where(CMSAccount.id == account_id)
    result = await db.execute(stmt)
    account = result.scalar_one_or_none()
    
    if not account:
        raise HTTPException(status_code=404, detail="Account not found")
    
    return CMSAccountList(
        id=account.id,
        username=account.username,
        email=account.email,
        display_name=account.display_name,
        permissions=json.loads(account.permissions) if account.permissions else [],
        created_at=account.created_at
    )

# ============ CREATE ACCOUNT (Admin only) ============
@router.post("/accounts", response_model=CMSAccountList)
async def create_account(
    payload: CMSAccountCreate,
    db: AsyncSession = Depends(get_db),
    current_user: CMSAccount = Depends(get_current_user)
):
    """Create new CMS account (requires admin-management permission)"""
    check_permission(current_user, "admin-management")
    
    # Check if username or email already exists
    stmt = select(CMSAccount).where(
        (CMSAccount.username == payload.username) | (CMSAccount.email == payload.email)
    )
    result = await db.execute(stmt)
    existing = result.scalar_one_or_none()
    
    if existing:
        raise HTTPException(status_code=400, detail="Username or email already exists")
    
    # Validate permissions
    invalid_perms = [p for p in payload.permissions if p not in AVAILABLE_PERMISSIONS]
    if invalid_perms:
        raise HTTPException(
            status_code=400, 
            detail=f"Invalid permissions: {', '.join(invalid_perms)}"
        )
    
    # Create new account
    new_account = CMSAccount(
        username=payload.username,
        email=payload.email,
        password_hash=bcrypt.hash(payload.password),
        display_name=payload.display_name,
        permissions=json.dumps(payload.permissions)
    )
    
    db.add(new_account)
    await db.commit()
    await db.refresh(new_account)
    
    return CMSAccountList(
        id=new_account.id,
        username=new_account.username,
        email=new_account.email,
        display_name=new_account.display_name,
        permissions=payload.permissions,
        created_at=new_account.created_at
    )

# ============ UPDATE ACCOUNT ============
@router.put("/accounts/{account_id}", response_model=CMSAccountList)
async def update_account(
    account_id: int,
    payload: CMSAccountUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: CMSAccount = Depends(get_current_user)
):
    """Update CMS account (user can update their own, admin can update any)"""
    stmt = select(CMSAccount).where(CMSAccount.id == account_id)
    result = await db.execute(stmt)
    account = result.scalar_one_or_none()
    
    if not account:
        raise HTTPException(status_code=404, detail="Account not found")
    
    # Permission check
    try:
        current_permissions = json.loads(current_user.permissions) if current_user.permissions else []
    except json.JSONDecodeError:
        current_permissions = []
    
    is_admin = "admin-management" in current_permissions
    is_self = current_user.id == account_id
    
    if not is_self and not is_admin:
        raise HTTPException(status_code=403, detail="Permission denied")
    
    # Update fields
    if payload.email:
        # Check email uniqueness
        stmt = select(CMSAccount).where(
            CMSAccount.email == payload.email,
            CMSAccount.id != account_id
        )
        result = await db.execute(stmt)
        if result.scalar_one_or_none():
            raise HTTPException(status_code=400, detail="Email already in use")
        account.email = payload.email
    
    if payload.display_name:
        account.display_name = payload.display_name
    
    if payload.password:
        account.password_hash = bcrypt.hash(payload.password)
    
    # Only admin can update permissions
    if payload.permissions is not None:
        if not is_admin:
            raise HTTPException(
                status_code=403, 
                detail="Only admins can update permissions"
            )
        
        # Validate permissions
        invalid_perms = [p for p in payload.permissions if p not in AVAILABLE_PERMISSIONS]
        if invalid_perms:
            raise HTTPException(
                status_code=400, 
                detail=f"Invalid permissions: {', '.join(invalid_perms)}"
            )
        
        account.permissions = json.dumps(payload.permissions)
    
    await db.commit()
    await db.refresh(account)
    
    return CMSAccountList(
        id=account.id,
        username=account.username,
        email=account.email,
        display_name=account.display_name,
        permissions=json.loads(account.permissions) if account.permissions else [],
        created_at=account.created_at
    )

# ============ DELETE ACCOUNT (Admin only) ============
@router.delete("/accounts/{account_id}")
async def delete_account(
    account_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: CMSAccount = Depends(get_current_user)
):
    """Delete CMS account (requires admin-management permission)"""
    check_permission(current_user, "admin-management")
    
    if current_user.id == account_id:
        raise HTTPException(status_code=400, detail="Cannot delete your own account")
    
    stmt = select(CMSAccount).where(CMSAccount.id == account_id)
    result = await db.execute(stmt)
    account = result.scalar_one_or_none()
    
    if not account:
        raise HTTPException(status_code=404, detail="Account not found")
    
    await db.delete(account)
    await db.commit()
    
    return {"message": "Account deleted successfully"}

# ============ GET AVAILABLE PERMISSIONS ============
@router.get("/permissions/available")
async def get_available_permissions(
    db: AsyncSession = Depends(get_db),
    current_user: CMSAccount = Depends(get_current_user)
):
    """Get list of all available permissions (from DB)"""
    check_permission(current_user, "admin-management")

    stmt = select(CMSPermission)
    result = await db.execute(stmt)
    perms = result.scalars().all()

    return {
        "permissions": [p.code for p in perms],
        "descriptions": {p.code: p.description for p in perms if p.description}
    }

    
    # ============ CREATE NEW PERMISSION ============
@router.post("/permissions", response_model=CMSPermissionResponse)
async def create_permission(
    payload: CMSPermissionCreate,
    db: AsyncSession = Depends(get_db),
    current_user: CMSAccount = Depends(get_current_user)
):
    """Create a new permission dynamically (requires admin-management permission)"""
    check_permission(current_user, "admin-management")

    # Check duplicate
    stmt = select(CMSPermission).where(CMSPermission.code == payload.code)
    result = await db.execute(stmt)
    existing = result.scalar_one_or_none()
    if existing:
        raise HTTPException(status_code=400, detail="Permission already exists")

    new_perm = CMSPermission(code=payload.code, description=payload.description)
    db.add(new_perm)
    await db.commit()
    await db.refresh(new_perm)

    return new_perm
