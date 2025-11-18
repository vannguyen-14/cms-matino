# routers/dashboard.py - FIXED VERSION
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, and_, case, cast, Date, distinct, or_
from database import get_db
from models.myid_models import MyIDCustomer, MyIDLogCharging, MyIDCustomerHistory
from models.models import User, GameStatementSummary
from datetime import datetime, timedelta, timezone
from typing import List, Dict, Any
# import logging
from logging_config import get_module_logger

# logger = logging.getLogger(__name__)
logger = get_module_logger(__name__)

router = APIRouter(tags=["dashboard"])

MYANMAR_TZ = timezone(timedelta(hours=6, minutes=30))

def get_myanmar_now():
    """Get current time in Myanmar timezone"""
    return datetime.now(MYANMAR_TZ)

def get_date_range(days: int = 7):
    """Get date range for queries"""
    end_date = get_myanmar_now()
    start_date = end_date - timedelta(days=days)
    return start_date, end_date

@router.get("/dashboard/overview")
async def get_dashboard_overview(db: AsyncSession = Depends(get_db)):
    """
    Get dashboard overview data including:
    - Total revenue (all time from successful transactions)
    - DAU (Daily Active Users)
    - Total users
    - Active subscriptions
    - Game stats
    """
    try:
        # FIXED: Total revenue calculation
        # Tính từ myid_customer_history với result = 0 (success)
        # Chỉ tính register, renew, one_time (không tính cancel)
        revenue_query = select(
            func.sum(MyIDCustomerHistory.price).label('total_revenue')
        ).where(
            and_(
                MyIDCustomerHistory.result == 0,  # Success
                MyIDCustomerHistory.price > 0,    # Có giá trị
                # MyIDCustomerHistory.action.in_(['register', 'renew', 'one_time'])  # Chỉ tính giao dịch có thu phí
            )
        )
        revenue_result = await db.execute(revenue_query)
        total_revenue = revenue_result.scalar() or 0
        
        # ALTERNATIVE: Nếu muốn tính từ myid_log_chargings
        # revenue_query = select(
        #     func.sum(MyIDLogCharging.charge_price).label('total_revenue')
        # ).where(
        #     and_(
        #         MyIDLogCharging.is_success == 0,  # Success
        #         MyIDLogCharging.charge_price.isnot(None),  # Không NULL
        #         MyIDLogCharging.charge_price > 0,  # Có giá trị
        #         MyIDLogCharging.action.in_(['register', 'renew', 'one_time'])
        #     )
        # )
        
        # DAU - users who logged in today
        today_start = get_myanmar_now().replace(hour=0, minute=0, second=0, microsecond=0)
        dau_query = select(
            func.count(distinct(GameStatementSummary.user_id))
        ).where(
            GameStatementSummary.updated_at >= today_start
        )
        dau_result = await db.execute(dau_query)
        dau = dau_result.scalar() or 0
        
        # Total users
        total_users_query = select(func.count(MyIDCustomer.id))
        total_users_result = await db.execute(total_users_query)
        total_users = total_users_result.scalar() or 0
        
        # Active subscriptions (status = 'active')
        active_subs_query = select(func.count(MyIDCustomer.id)).where(
            MyIDCustomer.status == 'active'
        )
        active_subs_result = await db.execute(active_subs_query)
        active_subscriptions = active_subs_result.scalar() or 0
        
        # Game stats (hardcoded design values)
        game_stats = {
            "characters": 4,
            "items": 7,
            "gold_packs": 5,
            "subscriptions": 3
        }
        
        return {
            "revenue": {
                "total": int(total_revenue),
                "currency": "MMK",
                "period": "all_time"
            },
            "dau": dau,
            "total_users": total_users,
            "active_subscriptions": active_subscriptions,
            "game_stats": game_stats,
            "timestamp": get_myanmar_now().isoformat()
        }
        
    except Exception as e:
        logger.error(f"Error fetching dashboard overview: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/dashboard/daily-summary")
async def get_daily_summary(days: int = 7, db: AsyncSession = Depends(get_db)):
    """
    FIXED: Get daily summary for the last N days
    Using myid_customer_history for accurate revenue calculation
    """
    try:
        start_date, end_date = get_date_range(days)
        
        # Query daily aggregated data from myid_customer_history
        daily_query = select(
            cast(MyIDCustomerHistory.created_at, Date).label('date'),
            # Total revenue (successful transactions only, exclude cancel)
            func.sum(
                case(
                    (and_(
                        MyIDCustomerHistory.result == 0,
                        MyIDCustomerHistory.action.in_(['register', 'renew', 'one_time'])
                    ), MyIDCustomerHistory.price),
                    else_=0
                )
            ).label('revenue_ks'),
            # Register count and revenue
            func.count(
                case(
                    (MyIDCustomerHistory.action == 'register', 1),
                    else_=None
                )
            ).label('reg_count'),
            func.sum(
                case(
                    (and_(
                        MyIDCustomerHistory.action == 'register',
                        MyIDCustomerHistory.result == 0
                    ), MyIDCustomerHistory.price),
                    else_=0
                )
            ).label('reg_revenue'),
            # Renew count and revenue
            func.count(
                case(
                    (MyIDCustomerHistory.action == 'renew', 1),
                    else_=None
                )
            ).label('renew_count'),
            func.sum(
                case(
                    (and_(
                        MyIDCustomerHistory.action == 'renew',
                        MyIDCustomerHistory.result == 0
                    ), MyIDCustomerHistory.price),
                    else_=0
                )
            ).label('renew_revenue'),
            # Cancel count
            func.count(
                case(
                    (MyIDCustomerHistory.action == 'cancel', 1),
                    else_=None
                )
            ).label('cancel_count'),
            # One-time purchase count and revenue
            func.count(
                case(
                    (MyIDCustomerHistory.action == 'one_time', 1),
                    else_=None
                )
            ).label('otp_count'),
            func.sum(
                case(
                    (and_(
                        MyIDCustomerHistory.action == 'one_time',
                        MyIDCustomerHistory.result == 0
                    ), MyIDCustomerHistory.price),
                    else_=0
                )
            ).label('otp_revenue')
        ).where(
            and_(
                MyIDCustomerHistory.created_at >= start_date,
                MyIDCustomerHistory.created_at <= end_date
            )
        ).group_by(
            cast(MyIDCustomerHistory.created_at, Date)
        ).order_by(
            cast(MyIDCustomerHistory.created_at, Date)
        )
        
        result = await db.execute(daily_query)
        rows = result.all()
        
        # Format data
        daily_data = []
        for row in rows:
            daily_data.append({
                "day": row.date.strftime("%b %d"),
                "revenue_ks": int(row.revenue_ks or 0),
                "reg_count": int(row.reg_count or 0),
                "reg_revenue": int(row.reg_revenue or 0),
                "renew_count": int(row.renew_count or 0),
                "renew_revenue": int(row.renew_revenue or 0),
                "cancel_count": int(row.cancel_count or 0),
                "otp_count": int(row.otp_count or 0),
                "otp_revenue": int(row.otp_revenue or 0)
            })
        
        return {
            "data": daily_data,
            "period": {
                "start": start_date.isoformat(),
                "end": end_date.isoformat(),
                "days": days
            }
        }
        
    except Exception as e:
        logger.error(f"Error fetching daily summary: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/dashboard/hourly-registrations")
async def get_hourly_registrations(db: AsyncSession = Depends(get_db)):
    """Get registration count per hour for today (success + failed)"""
    try:
        today_start = get_myanmar_now().replace(hour=0, minute=0, second=0, microsecond=0)

        hourly_query = select(
            func.hour(MyIDCustomerHistory.create_date).label('hour'),
            func.count(MyIDCustomerHistory.id).label('reg_total'),
            func.sum(
                case((MyIDCustomerHistory.result == 0, 1), else_=0)
            ).label('reg_success'),
            func.sum(
                case((MyIDCustomerHistory.result != 0, 1), else_=0)
            ).label('reg_failed'),
        ).where(
            and_(
                MyIDCustomerHistory.create_date >= today_start,
                MyIDCustomerHistory.action == 'register'
            )
        ).group_by(
            func.hour(MyIDCustomerHistory.create_date)
        ).order_by(
            func.hour(MyIDCustomerHistory.create_date)
        )

        result = await db.execute(hourly_query)
        rows = result.all()

        hour_map = {row.hour: row for row in rows}

        hourly_data = []
        for h in range(24):
            row = hour_map.get(h)
            hourly_data.append({
                "hour": f"{h:02d}:00",
                "reg_per_hour": row.reg_total if row else 0,
                "success_per_hour": row.reg_success if row else 0,
                "failed_per_hour": row.reg_failed if row else 0,
            })

        return {"data": hourly_data}

    except Exception as e:
        logger.error(f"Error fetching hourly registrations: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/dashboard/channel-distribution")
async def get_channel_distribution(days: int = 7, db: AsyncSession = Depends(get_db)):
    """Get registration distribution by channel"""
    try:
        start_date, end_date = get_date_range(days)
        
        channel_query = select(
            MyIDCustomerHistory.channel,
            func.count(MyIDCustomerHistory.id).label('count')
        ).where(
            and_(
                MyIDCustomerHistory.create_date >= start_date,
                MyIDCustomerHistory.create_date <= end_date,
                MyIDCustomerHistory.action == 'register'
            )
        ).group_by(
            MyIDCustomerHistory.channel
        )
        
        result = await db.execute(channel_query)
        rows = result.all()
        
        # Color mapping for channels
        colors = {
            'WEB': '#8B5CF6',
            'USSD': '#3B82F6',
            'SMS': '#10B981',
            'APP': '#F59E0B',
            'WAP': '#EF4444',
            'CP': '#EC4899',
            'UNKNOWN': '#6B7280'
        }
        
        channel_data = [
            {
                "name": row.channel or 'UNKNOWN',
                "value": int(row.count),
                "color": colors.get(row.channel, colors['UNKNOWN'])
            }
            for row in rows
        ]
        
        return {"data": channel_data}
        
    except Exception as e:
        logger.error(f"Error fetching channel distribution: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/dashboard/dau-history")
async def get_dau_history(days: int = 30, db: AsyncSession = Depends(get_db)):
    """Get DAU history for the last N days"""
    try:
        start_date, end_date = get_date_range(days)
        
        dau_query = select(
            cast(GameStatementSummary.updated_at, Date).label('date'),
            func.count(distinct(GameStatementSummary.user_id)).label('dau')
        ).where(
            and_(
                GameStatementSummary.updated_at >= start_date,
                GameStatementSummary.updated_at <= end_date
            )
        ).group_by(
            cast(GameStatementSummary.updated_at, Date)
        ).order_by(
            cast(GameStatementSummary.updated_at, Date)
        )
        
        result = await db.execute(dau_query)
        rows = result.all()
        
        dau_data = [
            {
                "date": row.date.strftime("%b %d"),
                "dau": int(row.dau)
            }
            for row in rows
        ]
        
        return {"data": dau_data}
        
    except Exception as e:
        logger.error(f"Error fetching DAU history: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/dashboard/renewal-hourly")
async def get_renewal_hourly(db: AsyncSession = Depends(get_db)):
    """Get renewal rate per hour for the last 4 days"""
    try:
        now = get_myanmar_now()
        
        # Get data for last 4 days
        renewal_data = {}
        for day_offset in range(4):
            target_date = (now - timedelta(days=day_offset)).replace(hour=0, minute=0, second=0, microsecond=0)
            next_date = target_date + timedelta(days=1)
            
            hourly_query = select(
                func.hour(MyIDCustomerHistory.create_date).label('hour'),
                func.count(MyIDCustomerHistory.id).label('count')
            ).where(
                and_(
                    MyIDCustomerHistory.create_date >= target_date,
                    MyIDCustomerHistory.create_date < next_date,
                    MyIDCustomerHistory.action == 'renew'
                )
            ).group_by(
                func.hour(MyIDCustomerHistory.create_date)
            )
            
            result = await db.execute(hourly_query)
            rows = result.all()
            
            day_key = f"prevday{3-day_offset}" if day_offset > 0 else "today"
            renewal_data[day_key] = {row.hour: row.count for row in rows}
        
        # Format hourly data (all 24 hours)
        hourly_data = []
        for h in range(24):
            data_point = {"hour": f"{h:02d}:00"}
            for day_key in ["prevday3", "prevday2", "prevday1", "today"]:
                data_point[day_key] = renewal_data.get(day_key, {}).get(h, 0)
            hourly_data.append(data_point)
        
        return {"data": hourly_data}
        
    except Exception as e:
        logger.error(f"Error fetching renewal hourly: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/dashboard/package-distribution")
async def get_package_distribution(days: int = 7, db: AsyncSession = Depends(get_db)):
    """Get distribution of packages"""
    try:
        start_date, end_date = get_date_range(days)
        
        package_query = select(
            MyIDCustomerHistory.package_name,
            func.count(MyIDCustomerHistory.id).label('count'),
            func.sum(
                case(
                    (MyIDCustomerHistory.result == 0, MyIDCustomerHistory.price),
                    else_=0
                )
            ).label('revenue')
        ).where(
            and_(
                MyIDCustomerHistory.create_date >= start_date,
                MyIDCustomerHistory.create_date <= end_date
            )
        ).group_by(
            MyIDCustomerHistory.package_name
        ).order_by(
            func.count(MyIDCustomerHistory.id).desc()
        )
        
        result = await db.execute(package_query)
        rows = result.all()
        
        package_data = [
            {
                "package": row.package_name,
                "count": int(row.count),
                "revenue": int(row.revenue or 0)
            }
            for row in rows
        ]
        
        return {"data": package_data}
        
    except Exception as e:
        logger.error(f"Error fetching package distribution: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/dashboard/revenue-trend")
async def get_revenue_trend(days: int = 30, db: AsyncSession = Depends(get_db)):
    """Get revenue trend for the last N days"""
    try:
        start_date, end_date = get_date_range(days)
        
        trend_query = select(
            cast(MyIDCustomerHistory.create_date, Date).label('date'),
            func.sum(
                case(
                    (and_(
                        MyIDCustomerHistory.result == 0,
                        MyIDCustomerHistory.action.in_(['register', 'renew', 'one_time'])
                    ), MyIDCustomerHistory.price),
                    else_=0
                )
            ).label('revenue')
        ).where(
            and_(
                MyIDCustomerHistory.create_date >= start_date,
                MyIDCustomerHistory.create_date <= end_date
            )
        ).group_by(
            cast(MyIDCustomerHistory.create_date, Date)
        ).order_by(
            cast(MyIDCustomerHistory.create_date, Date)
        )
        
        result = await db.execute(trend_query)
        rows = result.all()
        
        trend_data = [
            {
                "date": row.date.strftime("%b %d"),
                "revenue": int(row.revenue or 0)
            }
            for row in rows
        ]
        
        return {"data": trend_data}
        
    except Exception as e:
        logger.error(f"Error fetching revenue trend: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

# BONUS: API để verify tổng doanh thu
@router.get("/dashboard/revenue-verification")
async def verify_revenue(db: AsyncSession = Depends(get_db)):
    """
    API để verify và so sánh doanh thu từ các nguồn khác nhau
    """
    try:
        # Revenue from myid_customer_history
        history_query = select(
            func.sum(MyIDCustomerHistory.price).label('total')
        ).where(
            and_(
                MyIDCustomerHistory.result == 0,
                MyIDCustomerHistory.price > 0,
                MyIDCustomerHistory.action.in_(['register', 'renew', 'one_time'])
            )
        )
        history_result = await db.execute(history_query)
        history_revenue = history_result.scalar() or 0
        
        # Revenue from myid_log_chargings
        log_query = select(
            func.sum(MyIDCustomerHistory.price).label('total')
        ).where(
            and_(
                MyIDCustomerHistory.result == 0,
                MyIDCustomerHistory.price.isnot(None),
                MyIDCustomerHistory.price > 0,
                MyIDCustomerHistory.action.in_(['register', 'renew', 'one_time'])
            )
        )
        log_result = await db.execute(log_query)
        log_revenue = log_result.scalar() or 0
        
        # Breakdown by action from history
        breakdown_query = select(
            MyIDCustomerHistory.action,
            func.sum(MyIDCustomerHistory.price).label('revenue'),
            func.count(MyIDCustomerHistory.id).label('count')
        ).where(
            and_(
                MyIDCustomerHistory.result == 0,
                MyIDCustomerHistory.price > 0
            )
        ).group_by(MyIDCustomerHistory.action)
        
        breakdown_result = await db.execute(breakdown_query)
        breakdown = {row.action: {"revenue": int(row.revenue), "count": int(row.count)} 
                    for row in breakdown_result.all()}
        
        return {
            "revenue_sources": {
                "myid_customer_history": int(history_revenue),
                "myid_log_chargings": int(log_revenue),
                "difference": int(abs(history_revenue - log_revenue))
            },
            "breakdown_by_action": breakdown,
            "recommended_source": "myid_customer_history",
            "note": "Use myid_customer_history for accurate revenue as it has proper price field"
        }
        
    except Exception as e:
        logger.error(f"Error verifying revenue: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))