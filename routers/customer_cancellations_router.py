# routers/customer_cancellations_router.py
from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, and_, cast, Date
from database import get_db
from models.myid_models import MyIDCustomerCancel
from datetime import datetime, date
from typing import Optional
# import logging
from logging_config import get_module_logger

router = APIRouter(tags=["Customer Cancellations"])
# logger = logging.getLogger(__name__)
logger = get_module_logger(__name__)

@router.get("/customer-cancellations")
async def get_customer_cancellations(
    page: int = Query(1, ge=1, description="Page number"),
    page_size: int = Query(20, ge=1, le=100, description="Items per page"),
    msisdn: Optional[str] = Query(None, description="Filter by MSISDN"),
    package_name: Optional[str] = Query(None, description="Filter by package name"),
    cancel_date_from: Optional[date] = Query(None, description="Filter cancel date from"),
    cancel_date_to: Optional[date] = Query(None, description="Filter cancel date to"),
    channel: Optional[str] = Query(None, description="Filter by channel"),
    db: AsyncSession = Depends(get_db)
):
    """
    Get customer cancellations with pagination and filters
    """
    try:
        # Build base query
        conditions = []
        
        if msisdn:
            # Cho phép tìm kiếm tự do, kể cả khi nhập 1 phần số
            search_value = msisdn.strip()
            conditions.append(MyIDCustomerCancel.msisdn.like(f"%{search_value}%"))

        
        if package_name:
            conditions.append(MyIDCustomerCancel.package_name.like(f"%{package_name}%"))
        
        if cancel_date_from:
            conditions.append(cast(MyIDCustomerCancel.cancel_date, Date) >= cancel_date_from)
        
        if cancel_date_to:
            conditions.append(cast(MyIDCustomerCancel.cancel_date, Date) <= cancel_date_to)
        
        if channel:
            conditions.append(MyIDCustomerCancel.channel == channel)
        
        # Count total records
        count_query = select(func.count()).select_from(MyIDCustomerCancel)
        if conditions:
            count_query = count_query.where(and_(*conditions))
        
        total_result = await db.execute(count_query)
        total_records = total_result.scalar()
        
        # Get paginated data
        offset = (page - 1) * page_size
        data_query = select(MyIDCustomerCancel).order_by(
            MyIDCustomerCancel.cancel_date.desc()
        ).offset(offset).limit(page_size)
        
        if conditions:
            data_query = data_query.where(and_(*conditions))
        
        result = await db.execute(data_query)
        cancellations = result.scalars().all()
        
        # Format response
        items = [
            {
                "id": c.id,
                "msisdn": c.msisdn,
                "package_name": c.package_name,
                "info": c.info,
                "channel": c.channel,
                "status": c.status,  # 0=success, 1=failed
                "create_date": c.create_date.isoformat() if c.create_date else None,
                "cancel_date": c.cancel_date.isoformat() if c.cancel_date else None,
                "cancel_reason": c.cancel_reason,
                "current_charged_date": c.current_charged_date.isoformat() if c.current_charged_date else None,
                "next_charge_date": c.next_charge_date.isoformat() if c.next_charge_date else None,
                "last_unreg": c.last_unreg.isoformat() if c.last_unreg else None,
                "transaction_id": c.transaction_id,
                "note": c.note,
                "created_at": c.created_at.isoformat() if c.created_at else None
            }
            for c in cancellations
        ]
        
        total_pages = (total_records + page_size - 1) // page_size
        
        logger.info(f"Retrieved {len(items)} cancellations, page {page}/{total_pages}")
        
        return {
            "success": True,
            "data": {
                "items": items,
                "pagination": {
                    "page": page,
                    "page_size": page_size,
                    "total_records": total_records,
                    "total_pages": total_pages
                }
            }
        }
        
    except Exception as e:
        logger.error(f"Error getting customer cancellations: {str(e)}")
        return {
            "success": False,
            "error": str(e)
        }

@router.get("/customer-cancellations/stats")
async def get_cancellation_stats(
    date_from: Optional[date] = Query(None, description="Stats from date"),
    date_to: Optional[date] = Query(None, description="Stats to date"),
    db: AsyncSession = Depends(get_db)
):
    """
    Get cancellation statistics
    """
    try:
        conditions = []
        
        if date_from:
            conditions.append(cast(MyIDCustomerCancel.cancel_date, Date) >= date_from)
        
        if date_to:
            conditions.append(cast(MyIDCustomerCancel.cancel_date, Date) <= date_to)
        
        # Total cancellations
        count_query = select(func.count()).select_from(MyIDCustomerCancel)
        if conditions:
            count_query = count_query.where(and_(*conditions))
        
        total_result = await db.execute(count_query)
        total_cancellations = total_result.scalar()
        
        # Success vs Failed
        success_query = select(func.count()).select_from(MyIDCustomerCancel).where(
            MyIDCustomerCancel.status == 0  # 0 = success
        )
        if conditions:
            success_query = success_query.where(and_(*conditions))
        
        success_result = await db.execute(success_query)
        successful_cancellations = success_result.scalar()
        
        failed_cancellations = total_cancellations - successful_cancellations
        
        # Group by package
        package_query = select(
            MyIDCustomerCancel.package_name,
            func.count(MyIDCustomerCancel.id).label('count')
        ).group_by(MyIDCustomerCancel.package_name).order_by(
            func.count(MyIDCustomerCancel.id).desc()
        )
        
        if conditions:
            package_query = package_query.where(and_(*conditions))
        
        package_result = await db.execute(package_query)
        by_package = {row.package_name: row.count for row in package_result.all()}
        
        # Group by channel
        channel_query = select(
            MyIDCustomerCancel.channel,
            func.count(MyIDCustomerCancel.id).label('count')
        ).group_by(MyIDCustomerCancel.channel).order_by(
            func.count(MyIDCustomerCancel.id).desc()
        )
        
        if conditions:
            channel_query = channel_query.where(and_(*conditions))
        
        channel_result = await db.execute(channel_query)
        by_channel = {row.channel: row.count for row in channel_result.all()}
        
        # Top cancellation reasons
        reason_query = select(
            MyIDCustomerCancel.cancel_reason,
            func.count(MyIDCustomerCancel.id).label('count')
        ).where(
            MyIDCustomerCancel.cancel_reason.isnot(None)
        ).group_by(MyIDCustomerCancel.cancel_reason).order_by(
            func.count(MyIDCustomerCancel.id).desc()
        ).limit(10)
        
        if conditions:
            reason_query = reason_query.where(and_(*conditions))
        
        reason_result = await db.execute(reason_query)
        top_reasons = [
            {"reason": row.cancel_reason, "count": row.count}
            for row in reason_result.all()
        ]
        
        return {
            "success": True,
            "data": {
                "total_cancellations": total_cancellations,
                "successful_cancellations": successful_cancellations,
                "failed_cancellations": failed_cancellations,
                "by_package": by_package,
                "by_channel": by_channel,
                "top_reasons": top_reasons
            }
        }
        
    except Exception as e:
        logger.error(f"Error getting cancellation stats: {str(e)}")
        return {
            "success": False,
            "error": str(e)
        }

@router.get("/customer-cancellations/packages")
async def get_cancellation_packages(
    db: AsyncSession = Depends(get_db)
):
    """
    Get list of unique package names from cancellations
    """
    try:
        query = select(MyIDCustomerCancel.package_name).distinct().order_by(
            MyIDCustomerCancel.package_name
        )
        result = await db.execute(query)
        packages = [row[0] for row in result.all()]
        
        return {
            "success": True,
            "data": packages
        }
        
    except Exception as e:
        logger.error(f"Error getting packages: {str(e)}")
        return {
            "success": False,
            "error": str(e)
        }

@router.get("/customer-cancellations/channels")
async def get_cancellation_channels(
    db: AsyncSession = Depends(get_db)
):
    """
    Get list of unique channels from cancellations
    """
    try:
        query = select(MyIDCustomerCancel.channel).distinct().order_by(
            MyIDCustomerCancel.channel
        )
        result = await db.execute(query)
        channels = [row[0] for row in result.all()]
        
        return {
            "success": True,
            "data": channels
        }
        
    except Exception as e:
        logger.error(f"Error getting channels: {str(e)}")
        return {
            "success": False,
            "error": str(e)
        }

@router.get("/customer-cancellations/daily-trend")
async def get_daily_cancellation_trend(
    days: int = Query(30, ge=1, le=90, description="Number of days to retrieve"),
    db: AsyncSession = Depends(get_db)
):
    """
    Get daily cancellation trend for the last N days
    """
    try:
        from datetime import timedelta
        
        end_date = datetime.now().date()
        start_date = end_date - timedelta(days=days)
        
        trend_query = select(
            cast(MyIDCustomerCancel.cancel_date, Date).label('date'),
            func.count(MyIDCustomerCancel.id).label('count')
        ).where(
            and_(
                cast(MyIDCustomerCancel.cancel_date, Date) >= start_date,
                cast(MyIDCustomerCancel.cancel_date, Date) <= end_date
            )
        ).group_by(
            cast(MyIDCustomerCancel.cancel_date, Date)
        ).order_by(
            cast(MyIDCustomerCancel.cancel_date, Date)
        )
        
        result = await db.execute(trend_query)
        
        trend_data = [
            {
                "date": row.date.strftime("%Y-%m-%d"),
                "count": row.count
            }
            for row in result.all()
        ]
        
        return {
            "success": True,
            "data": trend_data
        }
        
    except Exception as e:
        logger.error(f"Error getting daily trend: {str(e)}")
        return {
            "success": False,
            "error": str(e)
        }