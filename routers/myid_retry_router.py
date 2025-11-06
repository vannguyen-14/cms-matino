# routers/myid_retry_router.py
from fastapi import APIRouter, Depends, HTTPException, Query, BackgroundTasks
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, and_, or_
from database import get_db
from models.myid_models import MyIDCustomerHistory
from models.myid_retry_model import MyIDRetrySuccess, MyIDRetryFailed
from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime, timezone, timedelta
import httpx
import asyncio
from .myid_retry_queue import retry_queue
from services.myid_retry_service import call_web_charge_api
from models.myid_retry_queue_list_model import MyIDRetryQueueList
from logging_config import get_module_logger

logger = get_module_logger(__name__)
router = APIRouter(prefix="/herosaga/retry", tags=["MyID Retry Tool"])

MYANMAR_TZ = timezone(timedelta(hours=6, minutes=30))
WEB_CHARGE_URL = "https://apilocal.metatekvn.com/api/myid/web/charge"

# ====== Request/Response Models ======
class RetryRequest(BaseModel):
    limit: int = Field(..., ge=1, le=1000, description="Số lượng thuê bao muốn retry (1-1000)")
    retry_by: Optional[str] = Field(None, description="Username của CMS user thực hiện")

class RetryResponse(BaseModel):
    status: str
    message: str
    total_selected: int
    total_success: int = 0
    total_failed: int = 0
    processing_time: Optional[float] = None

class FailedSubscriber(BaseModel):
    id: int
    msisdn: str
    package_name: str
    create_date: datetime
    transaction_id: Optional[str]
    note: str

class RetryResultItem(BaseModel):
    id: int
    msisdn: str
    package_name: str
    retry_datetime: datetime
    mps_code: Optional[str]
    mps_message: Optional[str]
    retry_by: Optional[str]
    note: Optional[str]
    retry_count: Optional[int] = None  # Chỉ có trong failed
    
    
# ====== API Endpoints ======

@router.get("/failed-subscribers", response_model=dict)
async def get_failed_subscribers(
    limit: int = Query(100, ge=1, le=1000, description="Số lượng records"),
    offset: int = Query(0, ge=0, description="Offset"),
    db: AsyncSession = Depends(get_db)
):
    """
    Lấy danh sách thuê bao đang nằm trong bảng myid_retry_queue_list
    (do admin thêm thủ công để retry)
    """
    try:
        # Query danh sách pending hoặc đang xử lý
        stmt = select(MyIDRetryQueueList).where(
            MyIDRetryQueueList.status.in_(["pending", "processing"])
        ).order_by(MyIDRetryQueueList.create_date.desc()).limit(limit).offset(offset)

        result = await db.execute(stmt)
        queue_records = result.scalars().all()

        # Đếm tổng số record trong queue list
        count_stmt = select(func.count(MyIDRetryQueueList.id)).where(
            MyIDRetryQueueList.status.in_(["pending", "processing"])
        )
        total_result = await db.execute(count_stmt)
        total = total_result.scalar()

        return {
            "total": total,
            "limit": limit,
            "offset": offset,
            "data": [
                {
                    "id": record.id,
                    "msisdn": record.msisdn,
                    "package_name": record.package_name,
                    "create_date": record.create_date.isoformat(),
                    "transaction_id": record.original_transaction_id,
                    "status": record.status,
                    "source": record.source,
                    "note": record.note or "",
                }
                for record in queue_records
            ]
        }

    except Exception as e:
        logger.error(f"Error getting retry queue list: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))
    
    
@router.post("/execute", response_model=RetryResponse)
async def execute_retry(request: RetryRequest, db: AsyncSession = Depends(get_db)):
    """
    Lấy danh sách thuê bao cần retry từ bảng myid_retry_queue_list (status='pending'),
    đẩy vào asyncio queue cho worker xử lý nền.
    """
    try:
        stmt = select(MyIDRetryQueueList).where(
            MyIDRetryQueueList.status == 'pending'
        ).order_by(MyIDRetryQueueList.create_date.asc()).limit(request.limit)

        result = await db.execute(stmt)
        pending_records = result.scalars().all()

        if not pending_records:
            return RetryResponse(
                status="empty",
                message="No pending subscribers in queue",
                total_selected=0
            )

        for record in pending_records:
            await retry_queue.put({
                "id": record.id,
                "msisdn": record.msisdn,
                "package_name": record.package_name,
                "original_transaction_id": record.original_transaction_id,
                "retry_by": request.retry_by or "CMS_AUTO"
            })
            record.status = "processing"

        await db.commit()
        logger.info(f"📥 Queued {len(pending_records)} subscribers from retry_queue_list")

        return RetryResponse(
            status="queued",
            message=f"{len(pending_records)} subscribers added to retry queue",
            total_selected=len(pending_records)
        )

    except Exception as e:
        logger.error(f"Error queuing retry: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))
    

@router.get("/success-results", response_model=dict)
async def get_success_results(
    limit: int = Query(100, ge=1, le=1000),
    offset: int = Query(0, ge=0),
    db: AsyncSession = Depends(get_db)
):
    """Lấy danh sách retry thành công"""
    try:
        stmt = select(MyIDRetrySuccess).order_by(
            MyIDRetrySuccess.retry_datetime.desc()
        ).limit(limit).offset(offset)
        
        result = await db.execute(stmt)
        records = result.scalars().all()
        
        # Count total
        count_stmt = select(func.count(MyIDRetrySuccess.id))
        total_result = await db.execute(count_stmt)
        total = total_result.scalar()
        
        return {
            "total": total,
            "limit": limit,
            "offset": offset,
            "data": [
                {
                    "id": r.id,
                    "msisdn": r.msisdn,
                    "package_name": r.package_name,
                    "retry_datetime": r.retry_datetime.isoformat(),
                    "mps_code": r.mps_code,
                    "mps_message": r.mps_message,
                    "retry_by": r.retry_by,
                    "note": r.note,
                    "original_failed_datetime": r.original_failed_datetime.isoformat() if r.original_failed_datetime else None
                }
                for r in records
            ]
        }
        
    except Exception as e:
        logger.error(f"Error getting success results: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/failed-results", response_model=dict)
async def get_failed_results(
    limit: int = Query(100, ge=1, le=1000),
    offset: int = Query(0, ge=0),
    db: AsyncSession = Depends(get_db)
):
    """Lấy danh sách retry thất bại"""
    try:
        stmt = select(MyIDRetryFailed).order_by(
            MyIDRetryFailed.updated_at.desc()
        ).limit(limit).offset(offset)
        
        result = await db.execute(stmt)
        records = result.scalars().all()
        
        # Count total
        count_stmt = select(func.count(MyIDRetryFailed.id))
        total_result = await db.execute(count_stmt)
        total = total_result.scalar()
        
        return {
            "total": total,
            "limit": limit,
            "offset": offset,
            "data": [
                {
                    "id": r.id,
                    "msisdn": r.msisdn,
                    "package_name": r.package_name,
                    "retry_datetime": r.retry_datetime.isoformat(),
                    "retry_count": r.retry_count,
                    "mps_code": r.mps_code,
                    "mps_message": r.mps_message,
                    "last_error": r.last_error,
                    "retry_by": r.retry_by,
                    "note": r.note,
                    "original_failed_datetime": r.original_failed_datetime.isoformat() if r.original_failed_datetime else None
                }
                for r in records
            ]
        }
        
    except Exception as e:
        logger.error(f"Error getting failed results: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/stats", response_model=dict)
async def get_retry_stats(db: AsyncSession = Depends(get_db)):
    """Lấy thống kê retry"""
    try:
        # Total failed subscribers (chưa retry)
        failed_count_stmt = select(func.count(MyIDCustomerHistory.id)).where(
            and_(
                MyIDCustomerHistory.result == 1,
                MyIDCustomerHistory.action == 'register',
                MyIDCustomerHistory.note.like('%Error USSD time out%')
            )
        )
        failed_result = await db.execute(failed_count_stmt)
        total_failed = failed_result.scalar()
        
        # Total retry success
        success_count_stmt = select(func.count(MyIDRetrySuccess.id))
        success_result = await db.execute(success_count_stmt)
        total_success = success_result.scalar()
        
        # Total retry failed
        retry_failed_stmt = select(func.count(MyIDRetryFailed.id))
        retry_failed_result = await db.execute(retry_failed_stmt)
        total_retry_failed = retry_failed_result.scalar()
        
        # Success rate
        total_retried = total_success + total_retry_failed
        success_rate = (total_success / total_retried * 100) if total_retried > 0 else 0
        
        return {
            "total_failed_subscribers": total_failed,
            "total_retry_success": total_success,
            "total_retry_failed": total_retry_failed,
            "total_retried": total_retried,
            "success_rate": round(success_rate, 2),
            "pending_retry": total_failed
        }
        
    except Exception as e:
        logger.error(f"Error getting retry stats: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))