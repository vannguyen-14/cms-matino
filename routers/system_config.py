from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update
from typing import Optional
from pydantic import BaseModel
from database import get_db
from models.system_config import SystemConfig
from routers.cms_auth_router import get_current_user
from models.cms_account import CMSAccount
# import logging
from logging_config import get_module_logger

# logger = logging.getLogger(__name__)
logger = get_module_logger(__name__)

router = APIRouter(prefix="/herosaga/system-config", tags=["SystemConfig"])

# ===== Schemas =====
class ConfigResponse(BaseModel):
    config_key: str
    config_value: str
    config_type: str
    description: Optional[str] = None
    updated_at: str

class ConfigUpdate(BaseModel):
    config_value: str

# ===== Public API - No authentication required =====
@router.get("/public/landing-status")
async def get_landing_page_status(db: AsyncSession = Depends(get_db)):
    """
    🌍 Public API - Get landing page status (no auth required)
    Used by landing page to check if registration is enabled
    """
    try:
        result = await db.execute(
            select(SystemConfig).where(SystemConfig.config_key == 'landing_page_status')
        )
        config = result.scalar_one_or_none()
        
        if not config:
            # Default to 'on' if not found
            logger.warning("landing_page_status not found in DB, defaulting to 'on'")
            return {
                "status": "on",
                "message": "Default status (not configured in database)"
            }
        
        return {
            "status": config.config_value,
            "updated_at": config.updated_at.isoformat() if config.updated_at else None
        }
    except Exception as e:
        logger.error(f"Error getting landing page status: {str(e)}")
        # Return default on error to avoid breaking the landing page
        return {
            "status": "on",
            "message": "Error retrieving status, using default"
        }

# ===== Admin APIs - Require authentication =====
@router.get("/all")
async def get_all_configs(
    db: AsyncSession = Depends(get_db),
    current_user: CMSAccount = Depends(get_current_user)
):
    """
    Get all system configurations (admin only)
    """
    try:
        result = await db.execute(select(SystemConfig).order_by(SystemConfig.config_key))
        configs = result.scalars().all()
        
        return {
            "total": len(configs),
            "configs": [
                {
                    "id": c.id,
                    "config_key": c.config_key,
                    "config_value": c.config_value,
                    "config_type": c.config_type,
                    "description": c.description,
                    "updated_at": c.updated_at.isoformat() if c.updated_at else None
                }
                for c in configs
            ]
        }
    except Exception as e:
        logger.error(f"Error getting all configs: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/{config_key}")
async def get_config_by_key(
    config_key: str,
    db: AsyncSession = Depends(get_db),
    current_user: CMSAccount = Depends(get_current_user)
):
    """
    Get specific configuration by key
    """
    try:
        result = await db.execute(
            select(SystemConfig).where(SystemConfig.config_key == config_key)
        )
        config = result.scalar_one_or_none()
        
        if not config:
            raise HTTPException(status_code=404, detail=f"Config '{config_key}' not found")
        
        return {
            "config_key": config.config_key,
            "config_value": config.config_value,
            "config_type": config.config_type,
            "description": config.description,
            "updated_at": config.updated_at.isoformat() if config.updated_at else None
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting config {config_key}: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

@router.put("/{config_key}")
async def update_config(
    config_key: str,
    data: ConfigUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: CMSAccount = Depends(get_current_user)
):
    """
    Update configuration value
    """
    try:
        # Check if config exists
        result = await db.execute(
            select(SystemConfig).where(SystemConfig.config_key == config_key)
        )
        config = result.scalar_one_or_none()
        
        if not config:
            raise HTTPException(status_code=404, detail=f"Config '{config_key}' not found")
        
        # Validate value for landing_page_status
        if config_key == 'landing_page_status' and data.config_value not in ['on', 'off']:
            raise HTTPException(
                status_code=400, 
                detail="landing_page_status must be 'on' or 'off'"
            )
        
        # Update config
        await db.execute(
            update(SystemConfig)
            .where(SystemConfig.config_key == config_key)
            .values(
                config_value=data.config_value,
                updated_by=current_user.id
            )
        )
        await db.commit()
        
        logger.info(f"Config '{config_key}' updated to '{data.config_value}' by {current_user.username}")
        
        # Get updated config
        await db.refresh(config)
        
        return {
            "message": "Configuration updated successfully",
            "config": {
                "config_key": config.config_key,
                "config_value": config.config_value,
                "updated_at": config.updated_at.isoformat() if config.updated_at else None,
                "updated_by": current_user.username
            }
        }
    except HTTPException:
        raise
    except Exception as e:
        await db.rollback()
        logger.error(f"Error updating config {config_key}: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/toggle-landing-status")
async def toggle_landing_status(
    db: AsyncSession = Depends(get_db),
    current_user: CMSAccount = Depends(get_current_user)
):
    """
    Toggle landing page status between 'on' and 'off'
    """
    try:
        result = await db.execute(
            select(SystemConfig).where(SystemConfig.config_key == 'landing_page_status')
        )
        config = result.scalar_one_or_none()
        
        if not config:
            raise HTTPException(status_code=404, detail="landing_page_status not configured")
        
        # Toggle value
        new_value = 'off' if config.config_value == 'on' else 'on'
        
        await db.execute(
            update(SystemConfig)
            .where(SystemConfig.config_key == 'landing_page_status')
            .values(
                config_value=new_value,
                updated_by=current_user.id
            )
        )
        await db.commit()
        
        logger.info(f"Landing page status toggled to '{new_value}' by {current_user.username}")
        
        return {
            "message": f"Landing page status changed to '{new_value}'",
            "status": new_value,
            "updated_by": current_user.username
        }
    except HTTPException:
        raise
    except Exception as e:
        await db.rollback()
        logger.error(f"Error toggling landing status: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))