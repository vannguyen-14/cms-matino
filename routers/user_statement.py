from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, desc
from database import get_db
from models.models import GameStatement, User
from typing import Optional
import json
# import logging
from logging_config import get_module_logger

# logger = logging.getLogger(__name__)
logger = get_module_logger(__name__)

router = APIRouter()

@router.get("/user-statements")
async def get_user_statements(
    db: AsyncSession = Depends(get_db),
    page: int = Query(1, ge=1),
    limit: int = Query(50, ge=1, le=500),
    msisdn: Optional[str] = None,
    user_id: Optional[int] = None,
    session_id: Optional[str] = None,
    date_from: Optional[str] = None,
    date_to: Optional[str] = None
):
    """
    Get user statements with parsed stats and inventory info
    """
    try:
        query = select(GameStatement).join(User, GameStatement.user_id == User.id)
        if msisdn:
            query = query.where(User.msisdn.like(f"%{msisdn}%"))
        if user_id:
            query = query.where(GameStatement.user_id == user_id)
        if session_id:
            query = query.where(GameStatement.session_id.like(f"%{session_id}%"))
        if date_from:
            query = query.where(GameStatement.created_at >= date_from)
        if date_to:
            query = query.where(GameStatement.created_at <= date_to)

        # Count total
        count_query = select(func.count()).select_from(query.subquery())
        total = (await db.execute(count_query)).scalar()
        offset = (page - 1) * limit

        query = query.order_by(desc(GameStatement.updated_at)).offset(offset).limit(limit)
        result = await db.execute(query)
        statements = result.scalars().all()

        items = []
        for stmt in statements:
            # Get user info
            user_result = await db.execute(select(User).where(User.id == stmt.user_id))
            user = user_result.scalar_one_or_none()

            # Parse JSON safely
            try:
                data = json.loads(stmt.statement_json) if stmt.statement_json else {}
            except Exception as e:
                logger.warning(f"JSON parse error for statement {stmt.id}: {e}")
                data = {}

            # Extract fields
            coins = data.get("coins", 0)
            score = data.get("scores", 0)
            live = data.get("live", 0)
            ticket = data.get("ticket", 0)
            itemClock = data.get("itemClock", 0)
            itemMagnet = data.get("itemMagnet", 0)
            itemShield = data.get("itemShield", 0)
            itemAmmo = data.get("itemAmmo", 0)
            itemPowerUp = data.get("itemPowerUp", 0)
            freeSpin = data.get("freeSpin", 0)
            levelPlayed = data.get("levelPlayed", 0)

            # Find all skins that have value == 1
            owned_skins = [
                key for key, val in data.items()
                if key.lower().startswith("skin") and isinstance(val, (int, bool)) and val == 1
            ]

            items.append({
                "id": stmt.id,
                "user_id": stmt.user_id,
                "msisdn": user.msisdn if user else None,
                "display_name": user.display_name if user else None,
                "session_id": stmt.session_id,
                "score": score,
                "coins": coins,
                "live": live,
                "ticket": ticket,
                "itemClock": itemClock,
                "itemMagnet": itemMagnet,
                "itemShield": itemShield,
                "itemAmmo": itemAmmo,
                "itemPowerUp": itemPowerUp,
                "freeSpin": freeSpin,
                "levelPlayed": levelPlayed,
                "skins": owned_skins,
                # 👉 hiển thị updated_at thay vì created_at
                "updated_at": stmt.updated_at.isoformat() if stmt.updated_at else None,
            })

        return {
            "success": True,
            "data": items,
            "pagination": {
                "page": page,
                "limit": limit,
                "total": total,
                "total_pages": (total + limit - 1) // limit
            }
        }

    except Exception as e:
        logger.error(f"Error fetching user statements: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/user-statements/{statement_id}")
async def get_statement_detail(
    statement_id: int,
    db: AsyncSession = Depends(get_db)
):
    """
    Get detailed statement by ID
    """
    try:
        query = select(GameStatement).where(GameStatement.id == statement_id)
        result = await db.execute(query)
        statement = result.scalar_one_or_none()
        
        if not statement:
            raise HTTPException(status_code=404, detail="Statement not found")
        
        # Get user info
        user_query = select(User).where(User.id == statement.user_id)
        user_result = await db.execute(user_query)
        user = user_result.scalar_one_or_none()
        
        # Parse statement JSON
        try:
            statement_data = json.loads(statement.statement_json) if statement.statement_json else {}
        except:
            statement_data = {}
        
        return {
            "success": True,
            "data": {
                "id": statement.id,
                "user_id": statement.user_id,
                "msisdn": user.msisdn if user else None,
                "display_name": user.display_name if user else None,
                "session_id": statement.session_id,
                "file_name": statement.file_name,
                "payload_version": statement.payload_version,
                "statement_json": statement_data,
                "created_at": statement.created_at.isoformat() if statement.created_at else None,
                "updated_at": statement.updated_at.isoformat() if statement.updated_at else None
            }
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error fetching statement detail: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


