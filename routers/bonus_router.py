# routers/bonus_router.py
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from typing import List, Optional
# import logging
from datetime import datetime

from database import get_db
from services.mytel_bonus_service import MytelBonusService
from schemas.bonus_schemas import (
    AddLoyaltyRequest, AddLoyaltyResponse,
    BonusTransactionResponse, SearchTransactionRequest
)
from models.bonus_models import BonusTransaction
from logging_config import get_module_logger

# Lấy logger riêng cho module này
logger = get_module_logger(__name__)
router = APIRouter(prefix="/api/bonus", tags=["Bonus Gateway"])

@router.post("/add-loyalty", response_model=AddLoyaltyResponse)
async def add_loyalty_points(
    request: AddLoyaltyRequest,
    db: AsyncSession = Depends(get_db)
):
    """
    Tặng loyalty points cho user qua Mytel Bonus Gateway
    
    - **user_id**: ID của user trong hệ thống
    - **msisdn**: Số điện thoại (959xxxxxxxxx)
    - **points**: Số điểm (300, 500, 700, 1000, 1500, 2000, 4500, 7000, 8000, 10000)
    - **source**: Nguồn tặng điểm (GAME_REWARD, DAILY_LOGIN, ACHIEVEMENT, etc)
    - **source_id**: ID của nguồn (achievement_id, reward_id, etc)
    """
    transaction = None
    try:
        logger.info(f"Adding {request.points} loyalty points to user {request.user_id} ({request.msisdn})")
        
        # Initialize service
        bonus_service = MytelBonusService()
        
        # Generate unique ref_trans_id
        ref_trans_id = bonus_service.generate_ref_trans_id(request.user_id, "LOYALTY")
        
        # Create pending transaction record
        transaction = BonusTransaction(
            user_id=request.user_id,
            msisdn=request.msisdn,
            ref_trans_id=ref_trans_id,
            reward_type="LOYALTY",
            package_code=bonus_service.config.get_package_code(request.points),
            points=request.points,
            status="PENDING",
            source=request.source,
            source_id=request.source_id,
            note=request.note
        )
        db.add(transaction)
        await db.commit()
        await db.refresh(transaction)
        
        # Call Mytel API
        result = await bonus_service.add_loyalty_points(
            msisdn=request.msisdn,
            points=request.points,
            ref_trans_id=ref_trans_id,
            user_id=request.user_id
        )
        
        # Update transaction with result - check both success and status
        # Handle case where result["result"] can be string or dict
        is_successful = False
        if result.get("success"):
            result_data = result.get("result")
            if isinstance(result_data, dict):
                is_successful = result_data.get("status") == "SUCCESS"
        
        if is_successful:
            mytel_result = result.get("result", {})
            transaction.mytel_trans_id = mytel_result.get("id")
            transaction.mytel_loyalty_id = mytel_result.get("refLoyaltyId")
            transaction.status = "SUCCESS"
            transaction.completed_at = datetime.now()
            
            # Combine notes
            note_parts = []
            if request.note:
                note_parts.append(request.note)
            if mytel_result.get("note"):
                note_parts.append(mytel_result["note"])
            transaction.note = "\n".join(note_parts) if note_parts else None
            
        else:
            # Failed transaction - update status immediately
            result_data = result.get("result")
            if isinstance(result_data, dict):
                transaction.status = result_data.get("status", "FAIL")
            else:
                transaction.status = "FAIL"
            
            # Merge error messages from both levels
            error_msg = result.get("error_message") or result.get("message", "Unknown error")
            transaction.error_message = error_msg
            
            logger.warning(
                f"Transaction {ref_trans_id} failed: {error_msg}"
            )
        
        await db.commit()
        await db.refresh(transaction)
        
        # Build response
        return AddLoyaltyResponse(
            success=is_successful,
            ref_trans_id=ref_trans_id,
            mytel_trans_id=transaction.mytel_trans_id,
            mytel_loyalty_id=transaction.mytel_loyalty_id,
            status=transaction.status,
            message=result.get("message", "Unknown status"),
            points=request.points,
            msisdn=request.msisdn
        )
        
    except ValueError as e:
        logger.error(f"Validation error: {str(e)}")
        
        # Update transaction if it exists
        if transaction:
            try:
                transaction.status = "FAIL"
                transaction.error_message = f"Validation error: {str(e)}"
                await db.commit()
            except Exception as db_error:
                logger.error(f"Failed to update transaction on validation error: {db_error}")
                await db.rollback()
        
        raise HTTPException(status_code=400, detail=str(e))
        
    except Exception as e:
        logger.error(f"Error adding loyalty points: {str(e)}", exc_info=True)
        
        # Update transaction if it exists
        if transaction:
            try:
                transaction.status = "FAIL"
                transaction.error_message = f"System error: {str(e)}"
                await db.commit()
            except Exception as db_error:
                logger.error(f"Failed to update transaction on system error: {db_error}")
                await db.rollback()
        else:
            await db.rollback()
        
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/transactions", response_model=List[BonusTransactionResponse])
async def get_bonus_transactions(
    user_id: Optional[int] = Query(None, description="Filter by user ID"),
    msisdn: Optional[str] = Query(None, description="Filter by phone number"),
    status: Optional[str] = Query(None, description="Filter by status"),
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
    db: AsyncSession = Depends(get_db)
):
    """Lấy danh sách bonus transactions"""
    try:
        stmt = select(BonusTransaction)
        
        if user_id:
            stmt = stmt.where(BonusTransaction.user_id == user_id)
        if msisdn:
            stmt = stmt.where(BonusTransaction.msisdn == msisdn)
        if status:
            stmt = stmt.where(BonusTransaction.status == status)
        
        stmt = stmt.order_by(BonusTransaction.created_at.desc()).offset(skip).limit(limit)
        
        result = await db.execute(stmt)
        transactions = result.scalars().all()
        
        return transactions
        
    except Exception as e:
        logger.error(f"Error getting transactions: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/transactions/{ref_trans_id}", response_model=BonusTransactionResponse)
async def get_transaction_by_ref_id(
    ref_trans_id: str,
    db: AsyncSession = Depends(get_db)
):
    """Lấy transaction theo ref_trans_id"""
    try:
        stmt = select(BonusTransaction).where(BonusTransaction.ref_trans_id == ref_trans_id)
        result = await db.execute(stmt)
        transaction = result.scalar_one_or_none()
        
        if not transaction:
            raise HTTPException(status_code=404, detail="Transaction not found")
        
        return transaction
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting transaction: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/search")
async def search_mytel_transaction(
    request: SearchTransactionRequest
):
    """
    Tìm kiếm transaction trên Mytel Gateway
    
    - **trans_id**: Mytel transaction ID (UUID)
    - **ref_id**: Partner reference transaction ID
    """
    try:
        bonus_service = MytelBonusService()
        
        result = await bonus_service.search_transaction(
            trans_id=request.trans_id,
            ref_id=request.ref_id
        )
        
        return result
        
    except Exception as e:
        logger.error(f"Error searching transaction: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/verify/{ref_trans_id}")
async def verify_transaction(
    ref_trans_id: str,
    db: AsyncSession = Depends(get_db)
):
    """
    Xác minh trạng thái transaction và cập nhật DB
    Sử dụng transaction mới nhất nếu có nhiều kết quả từ Mytel
    """
    try:
        # Get local transaction
        stmt = select(BonusTransaction).where(BonusTransaction.ref_trans_id == ref_trans_id)
        result = await db.execute(stmt)
        transaction = result.scalar_one_or_none()
        
        if not transaction:
            raise HTTPException(status_code=404, detail="Transaction not found")
        
        # Verify with Mytel
        bonus_service = MytelBonusService()
        mytel_result = await bonus_service.search_transaction(ref_id=ref_trans_id)
        
        if mytel_result.get("success") and mytel_result.get("result"):
            # Get latest transaction from results
            mytel_trans = bonus_service.get_latest_transaction(mytel_result["result"])
            
            if mytel_trans:
                # Update transaction with latest info
                transaction.mytel_trans_id = mytel_trans.get("id")
                transaction.mytel_loyalty_id = mytel_trans.get("refLoyaltyId")
                transaction.status = mytel_trans.get("status", "UNKNOWN")
                
                # Handle error message
                if mytel_trans.get("errMessage"):
                    transaction.error_message = mytel_trans["errMessage"]
                
                # Update completion timestamp for successful transactions
                if transaction.status == "SUCCESS" and not transaction.completed_at:
                    transaction.completed_at = datetime.now()
                
                await db.commit()
                await db.refresh(transaction)
                
                logger.info(
                    f"Verified transaction {ref_trans_id}: status={transaction.status}, "
                    f"mytel_trans_id={transaction.mytel_trans_id}"
                )
            else:
                logger.warning(f"No valid transaction found in Mytel results for {ref_trans_id}")
        else:
            logger.warning(
                f"Failed to verify transaction {ref_trans_id} with Mytel: "
                f"{mytel_result.get('message')}"
            )
        
        return {
            "success": True,
            "transaction": BonusTransactionResponse.from_orm(transaction),
            "mytel_result": mytel_result,
            "total_mytel_results": len(mytel_result.get("result", []))
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error verifying transaction: {str(e)}")
        await db.rollback()
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/health")
async def health_check():
    """Health check endpoint"""
    return {
        "status": "healthy",
        "service": "Mytel Bonus Gateway Integration",
        "version": "1.1.1"
    }