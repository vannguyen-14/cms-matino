# routers/customer_history_router.py
from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, and_, cast, Date, desc
from database import get_db
from models.myid_models import MyIDCustomerHistory, MyIDLogCharging
from typing import Optional
from datetime import datetime, date
# import logging
from logging_config import get_module_logger

# Lấy logger riêng cho module này
logger = get_module_logger(__name__)

router = APIRouter(tags=["Customer History"])

def get_action_from_field(action: str) -> str:
    """Get action display text from action field"""
    if not action:
        return "Unknown"
    
    action_map = {
        "register": "Registration",
        "renew": "Renewal",
        "cancel": "Cancellation",
        "one_time": "One-time Purchase"
    }
    
    return action_map.get(action.lower(), action.title())


def get_status_info(result: int) -> tuple:
    """
    Get status text and type based on result field
    result: 0=success, 1=failed
    """
    if result == 0:
        return ("Success", "success")
    elif result == 1:
        return ("Failed", "error")
    else:
        return ("Unknown", "warning")


@router.get("/customer-history")
async def get_customer_history(
    db: AsyncSession = Depends(get_db),
    page: int = Query(1, ge=1, description="Page number"),
    page_size: int = Query(50, ge=1, le=500, description="Items per page"),
    msisdn: Optional[str] = Query(None, description="Filter by phone number"),
    package_name: Optional[str] = Query(None, description="Filter by package name"),
    action: Optional[str] = Query(None, description="Filter by action (register/renew/cancel/one_time)"),
    result: Optional[int] = Query(None, description="Filter by result (0=success, 1=failed)"),
    mps_command: Optional[str] = Query(None, description="Filter by MPS command"),
    channel: Optional[str] = Query(None, description="Filter by channel"),
    transaction_id: Optional[str] = Query(None, description="Filter by transaction ID"),
    start_datetime: Optional[datetime] = Query(None, description="Start datetime (YYYY-MM-DD HH:MM:SS)"),
    end_datetime: Optional[datetime] = Query(None, description="End datetime (YYYY-MM-DD HH:MM:SS)"),
    sort_by: str = Query("created_at", description="Sort field"),
    sort_order: str = Query("desc", description="Sort order (asc/desc)")
):
    """
    Get customer history with filtering and pagination
    
    Note: 
    - result field: 0=Success, 1=Failed
    - action field: register/renew/cancel/one_time
    """
    try:
        # Build base query
        query = select(MyIDCustomerHistory)
        count_query = select(func.count(MyIDCustomerHistory.id))
        
        # Apply filters
        conditions = []
        
        if msisdn:
            # Cho phép tìm kiếm tự do, kể cả khi nhập 1 phần số
            search_value = msisdn.strip()
            conditions.append(MyIDCustomerHistory.msisdn.like(f"%{search_value}%"))
        
        if package_name:
            conditions.append(MyIDCustomerHistory.package_name.like(f"%{package_name}%"))
        
        if action:
            conditions.append(MyIDCustomerHistory.action == action)
        
        if result is not None:
            conditions.append(MyIDCustomerHistory.result == result)
        
        if mps_command:
            conditions.append(MyIDCustomerHistory.mps_command.ilike(f"%{mps_command}%"))
        
        if channel:
            conditions.append(MyIDCustomerHistory.channel.like(f"%{channel}%"))
        
        if transaction_id:
            conditions.append(MyIDCustomerHistory.transaction_id.like(f"%{transaction_id}%"))
        
        if start_datetime:
            conditions.append(MyIDCustomerHistory.created_at >= start_datetime)

        if end_datetime:
            conditions.append(MyIDCustomerHistory.created_at <= end_datetime)

        
        if conditions:
            query = query.where(and_(*conditions))
            count_query = count_query.where(and_(*conditions))
        
        # Get total count
        total_result = await db.execute(count_query)
        total = total_result.scalar()
        
        # Apply sorting
        sort_column = getattr(MyIDCustomerHistory, sort_by, MyIDCustomerHistory.created_at)
        if sort_order.lower() == "desc":
            query = query.order_by(sort_column.desc())
        else:
            query = query.order_by(sort_column.asc())
        
        # Apply pagination
        offset = (page - 1) * page_size
        query = query.offset(offset).limit(page_size)
        
        # Execute query
        result_query = await db.execute(query)
        histories = result_query.scalars().all()
        
        # Format response
        items = []
        for history in histories:
            status_text, status_type = get_status_info(history.result)
            action_display = get_action_from_field(history.action)
            
            items.append({
                "id": history.id,
                "msisdn": history.msisdn,
                "package_name": history.package_name,
                "info": history.info,
                
                # Action from action field
                "action": history.action,
                "action_type": action_display,
                "mps_command": history.mps_command,
                
                # Status from result field: 0=Success, 1=Failed
                "result": history.result,
                "status_text": status_text,
                "status_type": status_type,
                
                "channel": history.channel,
                "price": history.price,
                "transaction_id": history.transaction_id,
                "create_date": history.create_date.isoformat() if history.create_date else None,
                "current_charged_date": history.current_charged_date.isoformat() if history.current_charged_date else None,
                "next_charge_date": history.next_charge_date.isoformat() if history.next_charge_date else None,
                "note": history.note,
                "created_at": history.created_at.isoformat() if history.created_at else None,
                "last_update": history.last_update.isoformat() if history.last_update else None
            })
        
        total_pages = (total + page_size - 1) // page_size
        
        logger.info(f"Retrieved {len(items)} customer history records (page {page}/{total_pages})")
        
        return {
            "success": True,
            "data": items,
            "pagination": {
                "page": page,
                "page_size": page_size,
                "total": total,
                "total_pages": total_pages
            },
            "filters": {
                "msisdn": msisdn,
                "package_name": package_name,
                "action": action,
                "result": result,
                "mps_command": mps_command,
                "channel": channel,
                "transaction_id": transaction_id,
                "start_date": start_datetime.isoformat() if start_datetime else None,
                "end_date": end_datetime.isoformat() if end_datetime else None
            }
        }
        
    except Exception as e:
        logger.error(f"Error retrieving customer history: {str(e)}")
        return {
            "success": False,
            "error": str(e),
            "data": [],
            "pagination": {"page": 1, "page_size": page_size, "total": 0, "total_pages": 0}
        }


@router.get("/customer-history/stats")
async def get_customer_history_stats(
    db: AsyncSession = Depends(get_db),
    start_datetime: Optional[datetime] = Query(None, description="Start datetime (YYYY-MM-DD HH:MM:SS)"),
    end_datetime: Optional[datetime] = Query(None, description="End datetime (YYYY-MM-DD HH:MM:SS)"),
    channel: Optional[str] = Query(None, description="Filter by channel"),
    action: Optional[str] = Query(None, description="Filter by action"),
    package_name: Optional[str] = Query(None, description="Filter by package"),
    result: Optional[int] = Query(None, description="Filter by result (0=success, 1=failed)"),
    msisdn: Optional[str] = Query(None, description="Filter by MSISDN"),
    transaction_id: Optional[str] = Query(None, description="Filter by transaction ID")
):
    """
    Get customer history statistics with filters
    Revenue now respects ALL filters
    """
    try:
        conditions = []
        
        if start_datetime:
            conditions.append(MyIDCustomerHistory.created_at >= start_datetime)
        
        if end_datetime:
            conditions.append(MyIDCustomerHistory.created_at <= end_datetime)
        
        if channel:
            conditions.append(MyIDCustomerHistory.channel.like(f"%{channel}%"))
        
        if action:
            conditions.append(MyIDCustomerHistory.action == action)
        
        if package_name:
            conditions.append(MyIDCustomerHistory.package_name.like(f"%{package_name}%"))
        
        if result is not None:
            conditions.append(MyIDCustomerHistory.result == result)
        
        if msisdn:
            search_value = msisdn.strip()
            conditions.append(MyIDCustomerHistory.msisdn.like(f"%{search_value}%"))
        
        if transaction_id:
            conditions.append(MyIDCustomerHistory.transaction_id.like(f"%{transaction_id}%"))
        
        # Total transactions
        count_query = select(func.count(MyIDCustomerHistory.id))
        if conditions:
            count_query = count_query.where(and_(*conditions))
        
        total_result = await db.execute(count_query)
        total_transactions = total_result.scalar()
        
        # Success vs Failed
        success_query = select(func.count(MyIDCustomerHistory.id)).where(
            MyIDCustomerHistory.result == 0
        )
        if conditions:
            success_query = success_query.where(and_(*conditions))
        
        success_result = await db.execute(success_query)
        successful = success_result.scalar()
        
        failed = total_transactions - successful
        
        # By action
        action_query = select(
            MyIDCustomerHistory.action,
            func.count(MyIDCustomerHistory.id).label('count')
        ).group_by(MyIDCustomerHistory.action)
        
        if conditions:
            action_query = action_query.where(and_(*conditions))
        
        action_result = await db.execute(action_query)
        by_action = {row.action or 'unknown': row.count for row in action_result.all()}
        
        # By package
        package_query = select(
            MyIDCustomerHistory.package_name,
            func.count(MyIDCustomerHistory.id).label('count')
        ).group_by(MyIDCustomerHistory.package_name).order_by(
            func.count(MyIDCustomerHistory.id).desc()
        ).limit(10)
        
        if conditions:
            package_query = package_query.where(and_(*conditions))
        
        package_result = await db.execute(package_query)
        by_package = {row.package_name: row.count for row in package_result.all()}
        
        # By channel
        channel_query = select(
            MyIDCustomerHistory.channel,
            func.count(MyIDCustomerHistory.id).label('count')
        ).group_by(MyIDCustomerHistory.channel).order_by(
            func.count(MyIDCustomerHistory.id).desc()
        )
        
        if conditions:
            channel_query = channel_query.where(and_(*conditions))
        
        channel_result = await db.execute(channel_query)
        by_channel = {row.channel: row.count for row in channel_result.all()}
        
        # ========================================
        # FIXED: Total revenue with ALL filters
        # ========================================
        revenue_conditions = [
            MyIDCustomerHistory.result == 0,  # Only successful
            # MyIDCustomerHistory.action.in_(['register', 'renew', 'one_time']),  # Chargeable actions
            MyIDCustomerHistory.price > 0  # Has price
        ]
        
        # Apply ALL filters to revenue query
        if start_datetime:
            revenue_conditions.append(MyIDCustomerHistory.created_at >= start_datetime)
        if end_datetime:
            revenue_conditions.append(MyIDCustomerHistory.created_at <= end_datetime)
        if channel:
            revenue_conditions.append(MyIDCustomerHistory.channel.like(f"%{channel}%"))
        if action:
            # Only apply action filter if it's a chargeable action
            if action in ['register', 'renew', 'one_time']:
                revenue_conditions.append(MyIDCustomerHistory.action == action)
        if package_name:
            revenue_conditions.append(MyIDCustomerHistory.package_name.like(f"%{package_name}%"))
        if msisdn:
            search_value = msisdn.strip()
            revenue_conditions.append(MyIDCustomerHistory.msisdn.like(f"%{search_value}%"))
        if transaction_id:
            revenue_conditions.append(MyIDCustomerHistory.transaction_id.like(f"%{transaction_id}%"))
        
        revenue_query = select(
            func.sum(MyIDCustomerHistory.price).label('total')
        ).where(and_(*revenue_conditions))
        
        revenue_result = await db.execute(revenue_query)
        total_revenue = revenue_result.scalar() or 0
        
        logger.info(f"Revenue calculation with filters: total={total_revenue}, conditions={len(revenue_conditions)}")
        
        return {
            "success": True,
            "stats": {
                "total_transactions": total_transactions,
                "successful": successful,
                "failed": failed,
                "success_rate": (successful / total_transactions * 100) if total_transactions > 0 else 0,
                "total_revenue": int(total_revenue),
                "by_action": by_action,
                "by_package": by_package,
                "by_channel": by_channel
            }
        }
        
    except Exception as e:
        logger.error(f"Error getting stats: {str(e)}")
        return {
            "success": False,
            "error": str(e)
        }

@router.get("/customer-history/channels")
async def get_available_channels(db: AsyncSession = Depends(get_db)):
    """Get list of unique channels"""
    try:
        query = select(MyIDCustomerHistory.channel).distinct().order_by(
            MyIDCustomerHistory.channel
        )
        result = await db.execute(query)
        channels = [row[0] for row in result.all() if row[0]]
        
        return {
            "success": True,
            "channels": channels
        }
    except Exception as e:
        logger.error(f"Error getting channels: {str(e)}")
        return {
            "success": False,
            "error": str(e),
            "channels": []
        }

@router.get("/customer-history/packages")
async def get_available_packages(db: AsyncSession = Depends(get_db)):
    """Get list of unique package names"""
    try:
        query = select(MyIDCustomerHistory.package_name).distinct().order_by(
            MyIDCustomerHistory.package_name
        )
        result = await db.execute(query)
        packages = [row[0] for row in result.all() if row[0]]
        
        return {
            "success": True,
            "packages": packages
        }
    except Exception as e:
        logger.error(f"Error getting packages: {str(e)}")
        return {
            "success": False,
            "error": str(e),
            "packages": []
        }


@router.get("/customer-history/channels")
async def get_available_channels(db: AsyncSession = Depends(get_db)):
    """Get list of unique channels"""
    try:
        query = select(MyIDCustomerHistory.channel).distinct().order_by(
            MyIDCustomerHistory.channel
        )
        result = await db.execute(query)
        channels = [row[0] for row in result.all() if row[0]]
        
        return {
            "success": True,
            "channels": channels
        }
    except Exception as e:
        logger.error(f"Error getting channels: {str(e)}")
        return {
            "success": False,
            "error": str(e),
            "channels": []
        }


@router.get("/customer-history/daily-trend")
async def get_daily_history_trend(
    days: int = Query(30, ge=1, le=90, description="Number of days"),
    db: AsyncSession = Depends(get_db),
    channel: Optional[str] = Query(None, description="Filter by channel"),
    action: Optional[str] = Query(None, description="Filter by action"),
    package_name: Optional[str] = Query(None, description="Filter by package"),
    result: Optional[int] = Query(None, description="Filter by result"),
    msisdn: Optional[str] = Query(None, description="Filter by MSISDN"),
    start_date: Optional[date] = Query(None, description="Custom start date"),
    end_date: Optional[date] = Query(None, description="Custom end date")
):
    """
    Get daily transaction trend with filters
    """
    try:
        from datetime import timedelta
        from sqlalchemy import case
        
        # Use custom dates if provided, otherwise use days parameter
        if start_date and end_date:
            query_start_date = start_date
            query_end_date = end_date
        else:
            query_end_date = datetime.now().date()
            query_start_date = query_end_date - timedelta(days=days)
        
        conditions = [
            cast(MyIDCustomerHistory.created_at, Date) >= query_start_date,
            cast(MyIDCustomerHistory.created_at, Date) <= query_end_date
        ]
        
        if channel:
            conditions.append(MyIDCustomerHistory.channel.like(f"%{channel}%"))
        
        if action:
            conditions.append(MyIDCustomerHistory.action == action)
        
        if package_name:
            conditions.append(MyIDCustomerHistory.package_name.like(f"%{package_name}%"))
        
        if result is not None:
            conditions.append(MyIDCustomerHistory.result == result)
        
        if msisdn:
            # Cho phép tìm kiếm tự do, kể cả khi nhập 1 phần số
            search_value = msisdn.strip()
            conditions.append(MyIDCustomerHistory.msisdn.like(f"%{search_value}%"))

        # FIX: Sử dụng case() đúng cách
        trend_query = select(
            cast(MyIDCustomerHistory.created_at, Date).label('date'),
            func.count(MyIDCustomerHistory.id).label('count'),
            func.sum(
                case(
                    (MyIDCustomerHistory.result == 0, 1),
                    else_=0
                )
            ).label('successful'),
            func.sum(
                case(
                    (MyIDCustomerHistory.result == 1, 1),
                    else_=0
                )
            ).label('failed')
        ).where(
            and_(*conditions)
        ).group_by(
            cast(MyIDCustomerHistory.created_at, Date)
        ).order_by(
            cast(MyIDCustomerHistory.created_at, Date)
        )
        
        result_data = await db.execute(trend_query)
        
        trend_data = [
            {
                "date": row.date.strftime("%Y-%m-%d"),
                "count": row.count,
                "successful": int(row.successful or 0),  # Ensure integer
                "failed": int(row.failed or 0)  # Ensure integer
            }
            for row in result_data.all()
        ]
        
        logger.info(f"Daily trend retrieved: {len(trend_data)} data points")
        
        return {
            "success": True,
            "data": trend_data
        }
        
    except Exception as e:
        logger.error(f"Error getting daily trend: {str(e)}")
        return {
            "success": False,
            "error": str(e),
            "data": []  # Return empty array instead of nothing
        }