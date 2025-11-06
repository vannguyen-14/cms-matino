# routers/subscriptions_router.py
from fastapi import APIRouter, Depends, Query, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, or_, and_, case, cast, Date
from database import get_db
from models.myid_models import MyIDCustomer, MyIDCustomerHistory, MyIDCustomerCancel
from typing import Optional, List
from pydantic import BaseModel
from datetime import datetime, date
from logging_config import get_module_logger

# Lấy logger riêng cho module này
logger = get_module_logger(__name__)

router = APIRouter(tags=["Subscriptions"])

class SubscriptionResponse(BaseModel):
    id: int
    msisdn: str
    package_name: str
    status: str
    create_date: Optional[datetime]
    current_charged_date: Optional[datetime]
    next_charge_date: Optional[datetime]
    last_unreg: Optional[datetime]
    price: int
    channel: str
    note: str
    info: Optional[str] = None
    
    class Config:
        from_attributes = True

class SubscriptionListResponse(BaseModel):
    total: int
    page: int
    page_size: int
    data: List[SubscriptionResponse]

class SubscriptionStatsResponse(BaseModel):
    total_users: int
    total_active: int
    total_inactive: int
    total_cancelled: int
    by_package: dict
    by_channel: dict
    revenue_potential: int

@router.get("/subscriptions", response_model=SubscriptionListResponse)
async def get_subscriptions(
    msisdn: Optional[str] = Query(None, description="Tìm kiếm theo số điện thoại"),
    status: Optional[str] = Query(None, description="Lọc theo trạng thái: active, inactive, cancelled, all"),
    package: Optional[str] = Query(None, description="Lọc theo package name"),
    channel: Optional[str] = Query(None, description="Lọc theo channel"),
    create_date_from: Optional[date] = Query(None, description="Lọc từ ngày tạo"),
    create_date_to: Optional[date] = Query(None, description="Lọc đến ngày tạo"),
    page: int = Query(1, ge=1, description="Trang hiện tại"),
    page_size: int = Query(10, ge=1, le=100, description="Số bản ghi mỗi trang"),
    db: AsyncSession = Depends(get_db)
):
    """
    Lấy danh sách subscriptions với khả năng tìm kiếm và phân trang
    """
    
    # Chuẩn hóa MSISDN nếu có
    if msisdn:
        search_value = msisdn.strip()
    
    # Build query dựa trên status
    if not status or status.lower() == "all":
        # Lấy tất cả: active + inactive + cancelled
        active_query = select(MyIDCustomer)
        cancelled_query = select(MyIDCustomerCancel)
        
        # Apply filters cho active/inactive
        active_conditions = []
        if msisdn:
            active_conditions.append(MyIDCustomer.msisdn.like(f"%{search_value}%"))
        if package:
            active_conditions.append(MyIDCustomer.package_name.like(f"%{package}%"))
        if channel:
            active_conditions.append(MyIDCustomer.channel == channel)
        if create_date_from:
            active_conditions.append(cast(MyIDCustomer.create_date, Date) >= create_date_from)
        if create_date_to:
            active_conditions.append(cast(MyIDCustomer.create_date, Date) <= create_date_to)
        
        if active_conditions:
            active_query = active_query.where(and_(*active_conditions))
        
        # Apply filters cho cancelled
        cancelled_conditions = []
        if msisdn:
            cancelled_conditions.append(MyIDCustomerCancel.msisdn.like(f"%{search_value}%"))
        if package:
            cancelled_conditions.append(MyIDCustomerCancel.package_name.like(f"%{package}%"))
        if channel:
            cancelled_conditions.append(MyIDCustomerCancel.channel == channel)
        if create_date_from:
            cancelled_conditions.append(cast(MyIDCustomerCancel.create_date, Date) >= create_date_from)
        if create_date_to:
            cancelled_conditions.append(cast(MyIDCustomerCancel.create_date, Date) <= create_date_to)
        
        if cancelled_conditions:
            cancelled_query = cancelled_query.where(and_(*cancelled_conditions))
        
        # Execute queries
        active_result = await db.execute(active_query)
        cancelled_result = await db.execute(cancelled_query)
        
        active_subs = active_result.scalars().all()
        cancelled_subs = cancelled_result.scalars().all()
        
        # Combine và format data
        all_subs = []
        
        for sub in active_subs:
            status_label = "Active" if sub.status == 'active' else "Inactive"
            all_subs.append({
                "id": sub.id,
                "msisdn": sub.msisdn,
                "package_name": sub.package_name,
                "status": status_label,
                "create_date": sub.create_date,
                "current_charged_date": sub.current_charged_date,
                "next_charge_date": sub.next_charge_date,
                "last_unreg": None,
                "price": sub.price,
                "channel": sub.channel,
                "note": sub.note,
                "info": sub.info
            })
        
        for sub in cancelled_subs:
            all_subs.append({
                "id": sub.id,
                "msisdn": sub.msisdn,
                "package_name": sub.package_name,
                "status": "Cancelled",
                "create_date": sub.create_date,
                "current_charged_date": sub.current_charged_date,
                "next_charge_date": None,
                "last_unreg": sub.cancel_date,
                "price": 0,
                "channel": sub.channel,
                "note": sub.note or sub.cancel_reason or "",
                "info": sub.info
            })
        
        # Sort by create_date desc
        all_subs.sort(key=lambda x: x["create_date"] or datetime.min, reverse=True)
        
        total = len(all_subs)
        
        # Pagination
        start = (page - 1) * page_size
        end = start + page_size
        paginated_data = all_subs[start:end]
        
    elif status.lower() == "active":
        # Chỉ lấy active subscriptions
        conditions = [MyIDCustomer.status == 'active']
        
        if msisdn:
            conditions.append(MyIDCustomer.msisdn.like(f"%{search_value}%"))
        if package:
            conditions.append(MyIDCustomer.package_name.like(f"%{package}%"))
        if channel:
            conditions.append(MyIDCustomer.channel == channel)
        if create_date_from:
            conditions.append(cast(MyIDCustomer.create_date, Date) >= create_date_from)
        if create_date_to:
            conditions.append(cast(MyIDCustomer.create_date, Date) <= create_date_to)
        
        # Count total
        count_query = select(func.count()).select_from(MyIDCustomer).where(and_(*conditions))
        total_result = await db.execute(count_query)
        total = total_result.scalar()
        
        # Get paginated data
        query = select(MyIDCustomer).where(and_(*conditions))
        query = query.order_by(MyIDCustomer.create_date.desc())
        query = query.offset((page - 1) * page_size).limit(page_size)
        
        result = await db.execute(query)
        subs = result.scalars().all()
        
        paginated_data = [{
            "id": sub.id,
            "msisdn": sub.msisdn,
            "package_name": sub.package_name,
            "status": "Active",
            "create_date": sub.create_date,
            "current_charged_date": sub.current_charged_date,
            "next_charge_date": sub.next_charge_date,
            "last_unreg": None,
            "price": sub.price,
            "channel": sub.channel,
            "note": sub.note,
            "info": sub.info
        } for sub in subs]
        
    elif status.lower() == "inactive":
        # Chỉ lấy inactive subscriptions
        conditions = [MyIDCustomer.status == 'inactive']
        
        if msisdn:
            conditions.append(MyIDCustomer.msisdn.like(f"%{search_value}%"))
        if package:
            conditions.append(MyIDCustomer.package_name.like(f"%{package}%"))
        if channel:
            conditions.append(MyIDCustomer.channel == channel)
        if create_date_from:
            conditions.append(cast(MyIDCustomer.create_date, Date) >= create_date_from)
        if create_date_to:
            conditions.append(cast(MyIDCustomer.create_date, Date) <= create_date_to)
        
        # Count total
        count_query = select(func.count()).select_from(MyIDCustomer).where(and_(*conditions))
        total_result = await db.execute(count_query)
        total = total_result.scalar()
        
        # Get paginated data
        query = select(MyIDCustomer).where(and_(*conditions))
        query = query.order_by(MyIDCustomer.create_date.desc())
        query = query.offset((page - 1) * page_size).limit(page_size)
        
        result = await db.execute(query)
        subs = result.scalars().all()
        
        paginated_data = [{
            "id": sub.id,
            "msisdn": sub.msisdn,
            "package_name": sub.package_name,
            "status": "Inactive",
            "create_date": sub.create_date,
            "current_charged_date": sub.current_charged_date,
            "next_charge_date": sub.next_charge_date,
            "last_unreg": None,
            "price": sub.price,
            "channel": sub.channel,
            "note": sub.note,
            "info": sub.info
        } for sub in subs]
        
    elif status.lower() == "cancelled":
        # Chỉ lấy cancelled subscriptions
        conditions = []
        
        if msisdn:
            conditions.append(MyIDCustomerCancel.msisdn.like(f"%{search_value}%"))
        if package:
            conditions.append(MyIDCustomerCancel.package_name.like(f"%{package}%"))
        if channel:
            conditions.append(MyIDCustomerCancel.channel == channel)
        if create_date_from:
            conditions.append(cast(MyIDCustomerCancel.create_date, Date) >= create_date_from)
        if create_date_to:
            conditions.append(cast(MyIDCustomerCancel.create_date, Date) <= create_date_to)
        
        # Count total
        count_query = select(func.count()).select_from(MyIDCustomerCancel)
        if conditions:
            count_query = count_query.where(and_(*conditions))
        
        total_result = await db.execute(count_query)
        total = total_result.scalar()
        
        # Get paginated data
        query = select(MyIDCustomerCancel)
        if conditions:
            query = query.where(and_(*conditions))
        
        query = query.order_by(MyIDCustomerCancel.cancel_date.desc())
        query = query.offset((page - 1) * page_size).limit(page_size)
        
        result = await db.execute(query)
        subs = result.scalars().all()
        
        paginated_data = [{
            "id": sub.id,
            "msisdn": sub.msisdn,
            "package_name": sub.package_name,
            "status": "Cancelled",
            "create_date": sub.create_date,
            "current_charged_date": sub.current_charged_date,
            "next_charge_date": None,
            "last_unreg": sub.cancel_date,
            "price": 0,
            "channel": sub.channel,
            "note": sub.note or sub.cancel_reason or "",
            "info": sub.info
        } for sub in subs]
        
    else:
        raise HTTPException(status_code=400, detail="Invalid status filter")
    
    return {
        "total": total,
        "page": page,
        "page_size": page_size,
        "data": paginated_data
    }

@router.get("/subscriptions/stats", response_model=SubscriptionStatsResponse)
async def get_subscription_stats(
    date_from: Optional[date] = Query(None, description="Thống kê từ ngày"),
    date_to: Optional[date] = Query(None, description="Thống kê đến ngày"),
    db: AsyncSession = Depends(get_db)
):
    """
    Lấy thống kê tổng quan về subscriptions
    """
    try:
        date_conditions = []
        if date_from:
            date_conditions.append(cast(MyIDCustomer.create_date, Date) >= date_from)
        if date_to:
            date_conditions.append(cast(MyIDCustomer.create_date, Date) <= date_to)

        # ===== ACTIVE =====
        active_query = select(func.count()).select_from(MyIDCustomer).where(MyIDCustomer.status == 'active')
        if date_conditions:
            active_query = active_query.where(and_(*date_conditions))
        total_active = (await db.execute(active_query)).scalar() or 0

        # ===== INACTIVE =====
        inactive_query = select(func.count()).select_from(MyIDCustomer).where(MyIDCustomer.status == 'inactive')
        if date_conditions:
            inactive_query = inactive_query.where(and_(*date_conditions))
        total_inactive = (await db.execute(inactive_query)).scalar() or 0

        # ===== CANCELLED =====
        cancelled_conditions = []
        if date_from:
            cancelled_conditions.append(cast(MyIDCustomerCancel.create_date, Date) >= date_from)
        if date_to:
            cancelled_conditions.append(cast(MyIDCustomerCancel.create_date, Date) <= date_to)
        cancelled_query = select(func.count()).select_from(MyIDCustomerCancel)
        if cancelled_conditions:
            cancelled_query = cancelled_query.where(and_(*cancelled_conditions))
        total_cancelled = (await db.execute(cancelled_query)).scalar() or 0

        # ===== TOTAL USERS =====
        total_users = total_active + total_inactive + total_cancelled

        # ===== By Package & Channel & Revenue =====
        package_query = select(MyIDCustomer.package_name, func.count(MyIDCustomer.id).label('count'))\
            .where(MyIDCustomer.status == 'active').group_by(MyIDCustomer.package_name)
        if date_conditions:
            package_query = package_query.where(and_(*date_conditions))
        by_package = {row.package_name: row.count for row in (await db.execute(package_query)).all()}

        channel_query = select(MyIDCustomer.channel, func.count(MyIDCustomer.id).label('count'))\
            .where(MyIDCustomer.status == 'active').group_by(MyIDCustomer.channel)
        if date_conditions:
            channel_query = channel_query.where(and_(*date_conditions))
        by_channel = {row.channel: row.count for row in (await db.execute(channel_query)).all()}

        revenue_query = select(func.sum(MyIDCustomer.price)).where(MyIDCustomer.status == 'active')
        if date_conditions:
            revenue_query = revenue_query.where(and_(*date_conditions))
        revenue_potential = (await db.execute(revenue_query)).scalar() or 0

        return {
            "total_users": total_users,
            "total_active": total_active,
            "total_inactive": total_inactive,
            "total_cancelled": total_cancelled,
            "by_package": by_package,
            "by_channel": by_channel,
            "revenue_potential": int(revenue_potential)
        }

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/subscriptions/daily-trend")
async def get_daily_subscription_trend(
    days: int = Query(30, ge=1, le=90, description="Số ngày cần lấy"),
    db: AsyncSession = Depends(get_db)
):
    """
    Lấy xu hướng đăng ký hàng ngày trong N ngày gần đây
    """
    try:
        from datetime import timedelta
        
        end_date = datetime.now().date()
        start_date = end_date - timedelta(days=days)
        
        trend_query = select(
            cast(MyIDCustomer.create_date, Date).label('date'),
            func.count(MyIDCustomer.id).label('count')
        ).where(
            and_(
                cast(MyIDCustomer.create_date, Date) >= start_date,
                cast(MyIDCustomer.create_date, Date) <= end_date
            )
        ).group_by(
            cast(MyIDCustomer.create_date, Date)
        ).order_by(
            cast(MyIDCustomer.create_date, Date)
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
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/subscriptions/{msisdn}", response_model=List[SubscriptionResponse])
async def get_subscription_by_msisdn(
    msisdn: str,
    db: AsyncSession = Depends(get_db)
):
    """
    Lấy chi tiết subscription theo MSISDN (bao gồm cả active và cancelled)
    """
    if msisdn:
        search_value = msisdn.strip()
    
    # Get active/inactive subscriptions
    active_query = select(MyIDCustomer).where(MyIDCustomer.msisdn.like(f"%{search_value}%"))
    active_result = await db.execute(active_query)
    active_subs = active_result.scalars().all()
    
    # Get cancelled subscriptions
    cancelled_query = select(MyIDCustomerCancel).where(MyIDCustomerCancel.msisdn.like(f"%{search_value}%"))
    cancelled_result = await db.execute(cancelled_query)
    cancelled_subs = cancelled_result.scalars().all()
    
    if not active_subs and not cancelled_subs:
        raise HTTPException(status_code=404, detail="No subscriptions found for this MSISDN")
    
    result = []
    
    for sub in active_subs:
        status_label = "Active" if sub.status == 'active' else "Inactive"
        result.append(SubscriptionResponse(
            id=sub.id,
            msisdn=sub.msisdn,
            package_name=sub.package_name,
            status=status_label,
            create_date=sub.create_date,
            current_charged_date=sub.current_charged_date,
            next_charge_date=sub.next_charge_date,
            last_unreg=None,
            price=sub.price,
            channel=sub.channel,
            note=sub.note,
            info=sub.info
        ))
    
    for sub in cancelled_subs:
        result.append(SubscriptionResponse(
            id=sub.id,
            msisdn=sub.msisdn,
            package_name=sub.package_name,
            status="Cancelled",
            create_date=sub.create_date,
            current_charged_date=sub.current_charged_date,
            next_charge_date=None,
            last_unreg=sub.cancel_date,
            price=0,
            channel=sub.channel,
            note=sub.note or sub.cancel_reason or "",
            info=sub.info
        ))
    
    return result

@router.get("/subscriptions/packages/list")
async def get_available_packages(db: AsyncSession = Depends(get_db)):
    """
    Lấy danh sách các packages đang có trong hệ thống
    """
    try:
        # Get unique packages from active customers
        active_query = select(MyIDCustomer.package_name).distinct()
        active_result = await db.execute(active_query)
        active_packages = [row[0] for row in active_result.all()]
        
        # Get unique packages from cancelled customers
        cancelled_query = select(MyIDCustomerCancel.package_name).distinct()
        cancelled_result = await db.execute(cancelled_query)
        cancelled_packages = [row[0] for row in cancelled_result.all()]
        
        # Combine and deduplicate
        all_packages = list(set(active_packages + cancelled_packages))
        all_packages.sort()
        
        return {"packages": all_packages}
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/subscriptions/channels/list")
async def get_available_channels(db: AsyncSession = Depends(get_db)):
    """
    Lấy danh sách các channels đang có trong hệ thống
    """
    try:
        # Get unique channels from active customers
        active_query = select(MyIDCustomer.channel).distinct()
        active_result = await db.execute(active_query)
        active_channels = [row[0] for row in active_result.all()]
        
        # Get unique channels from cancelled customers
        cancelled_query = select(MyIDCustomerCancel.channel).distinct()
        cancelled_result = await db.execute(cancelled_query)
        cancelled_channels = [row[0] for row in cancelled_result.all()]
        
        # Combine and deduplicate
        all_channels = list(set(active_channels + cancelled_channels))
        all_channels.sort()
        
        return {"channels": all_channels}
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

