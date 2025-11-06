# routers/revenue_reports.py
"""
API báo cáo doanh thu từ MyID Customer History
- Tổng doanh thu tất cả thời gian
- Doanh thu theo khoảng thời gian (hôm nay, hôm qua, tuần này, tuần trước, tháng này, tháng trước)
- Doanh thu phân chia theo loại gói (subscription vs one-time)
- Chi tiết doanh thu theo từng gói cụ thể
- Xu hướng doanh thu theo ngày
"""
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, and_, or_, case, distinct
from database import get_db
from models.myid_models import MyIDCustomerHistory
from datetime import datetime, timedelta, timezone
from typing import Optional
# import logging
from logging_config import get_module_logger

# logger = logging.getLogger(__name__)
logger = get_module_logger(__name__)

router = APIRouter(tags=["revenue"])

MYANMAR_TZ = timezone(timedelta(hours=6, minutes=30))

# Danh sách gói subscription và one-time
SUBSCRIPTION_PACKAGES = ['DAILY', 'WEEKLY', 'MONTHLY']
ONETIME_PACKAGES = ['BUY1', 'BUY2', 'BUY3', 'BUY4', 'BUY5']

def get_time_ranges():
    """Lấy các mốc thời gian cần thiết (Myanmar timezone)"""
    now = datetime.now(MYANMAR_TZ)
    
    # Đầu ngày hôm nay
    today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    
    # Đầu ngày hôm qua
    yesterday_start = today_start - timedelta(days=1)
    
    # Đầu tuần này (Thứ 2)
    days_since_monday = now.weekday()
    week_start = today_start - timedelta(days=days_since_monday)
    
    # Đầu tuần trước
    last_week_start = week_start - timedelta(days=7)
    
    # Đầu tháng này
    month_start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    
    # Đầu tháng trước
    if month_start.month == 1:
        last_month_start = month_start.replace(year=month_start.year - 1, month=12)
    else:
        last_month_start = month_start.replace(month=month_start.month - 1)
    
    return {
        'now': now,
        'today_start': today_start,
        'yesterday_start': yesterday_start,
        'week_start': week_start,
        'last_week_start': last_week_start,
        'month_start': month_start,
        'last_month_start': last_month_start
    }

async def get_revenue_by_period(
    db: AsyncSession,
    start_time: datetime,
    end_time: datetime,
    package_filter: Optional[list] = None
):
    """Tính tổng doanh thu trong khoảng thời gian"""
    query = select(
        func.sum(MyIDCustomerHistory.price).label('total_revenue'),
        func.count(MyIDCustomerHistory.id).label('transaction_count')
    ).where(
        and_(
            MyIDCustomerHistory.result == 0,  # Success
            MyIDCustomerHistory.price > 0,     # Có thu phí
            MyIDCustomerHistory.created_at >= start_time,
            MyIDCustomerHistory.created_at < end_time
        )
    )
    
    # Thêm filter theo package nếu có
    if package_filter:
        query = query.where(MyIDCustomerHistory.package_name.in_(package_filter))
    
    result = await db.execute(query)
    row = result.first()
    
    return {
        'revenue': int(row.total_revenue or 0) if row and row.total_revenue else 0,
        'transactions': int(row.transaction_count or 0) if row and row.transaction_count else 0
    }

@router.get("/revenue/overview")
async def get_revenue_overview(
    db: AsyncSession = Depends(get_db)
):
    """
    Tổng quan doanh thu theo các khoảng thời gian
    """
    try:
        times = get_time_ranges()
        
        # 1. Tổng doanh thu tất cả thời gian
        total_query = select(
            func.sum(MyIDCustomerHistory.price).label('total_revenue'),
            func.count(MyIDCustomerHistory.id).label('transaction_count')
        ).where(
            and_(
                MyIDCustomerHistory.result == 0,
                MyIDCustomerHistory.price > 0
            )
        )
        total_result = await db.execute(total_query)
        total_row = total_result.first()
        
        # 2. Doanh thu hôm nay
        today = await get_revenue_by_period(db, times['today_start'], times['now'])
        
        # 3. Doanh thu hôm qua
        yesterday = await get_revenue_by_period(db, times['yesterday_start'], times['today_start'])
        
        # 4. Doanh thu tuần này
        this_week = await get_revenue_by_period(db, times['week_start'], times['now'])
        
        # 5. Doanh thu tuần trước
        last_week = await get_revenue_by_period(db, times['last_week_start'], times['week_start'])
        
        # 6. Doanh thu tháng này
        this_month = await get_revenue_by_period(db, times['month_start'], times['now'])
        
        # 7. Doanh thu tháng trước
        last_month = await get_revenue_by_period(db, times['last_month_start'], times['month_start'])
        
        return {
            "success": True,
            "timestamp": times['now'].isoformat(),
            "data": {
                "total": {
                    "revenue": int(total_row.total_revenue or 0) if total_row and total_row.total_revenue else 0,
                    "transactions": int(total_row.transaction_count or 0) if total_row and total_row.transaction_count else 0,
                    "currency": "MMK"
                },
                "today": {
                    **today,
                    "date": times['today_start'].strftime("%Y-%m-%d"),
                    "currency": "MMK"
                },
                "yesterday": {
                    **yesterday,
                    "date": times['yesterday_start'].strftime("%Y-%m-%d"),
                    "currency": "MMK"
                },
                "this_week": {
                    **this_week,
                    "start_date": times['week_start'].strftime("%Y-%m-%d"),
                    "end_date": times['now'].strftime("%Y-%m-%d"),
                    "currency": "MMK"
                },
                "last_week": {
                    **last_week,
                    "start_date": times['last_week_start'].strftime("%Y-%m-%d"),
                    "end_date": times['week_start'].strftime("%Y-%m-%d"),
                    "currency": "MMK"
                },
                "this_month": {
                    **this_month,
                    "month": times['month_start'].strftime("%Y-%m"),
                    "currency": "MMK"
                },
                "last_month": {
                    **last_month,
                    "month": times['last_month_start'].strftime("%Y-%m"),
                    "currency": "MMK"
                }
            }
        }
        
    except Exception as e:
        logger.error(f"Error in revenue overview: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/revenue/by-package-type")
async def get_revenue_by_package_type(
    db: AsyncSession = Depends(get_db)
):
    """
    Doanh thu phân chia theo loại gói (subscription vs one-time)
    """
    try:
        times = get_time_ranges()
        
        periods = {
            'today': (times['today_start'], times['now']),
            'yesterday': (times['yesterday_start'], times['today_start']),
            'this_week': (times['week_start'], times['now']),
            'last_week': (times['last_week_start'], times['week_start']),
            'this_month': (times['month_start'], times['now']),
            'last_month': (times['last_month_start'], times['month_start'])
        }
        
        result = {}
        
        for period_name, (start, end) in periods.items():
            # Doanh thu từ subscription
            subscription_revenue = await get_revenue_by_period(
                db, start, end, SUBSCRIPTION_PACKAGES
            )
            
            # Doanh thu từ one-time
            onetime_revenue = await get_revenue_by_period(
                db, start, end, ONETIME_PACKAGES
            )
            
            result[period_name] = {
                "subscription": {
                    **subscription_revenue,
                    "packages": SUBSCRIPTION_PACKAGES,
                    "currency": "MMK"
                },
                "one_time": {
                    **onetime_revenue,
                    "packages": ONETIME_PACKAGES,
                    "currency": "MMK"
                },
                "total": {
                    "revenue": subscription_revenue['revenue'] + onetime_revenue['revenue'],
                    "transactions": subscription_revenue['transactions'] + onetime_revenue['transactions'],
                    "currency": "MMK"
                }
            }
        
        return {
            "success": True,
            "timestamp": times['now'].isoformat(),
            "data": result
        }
        
    except Exception as e:
        logger.error(f"Error in revenue by package type: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/revenue/by-package-detail")
async def get_revenue_by_package_detail(
    period: str = Query("today", enum=["today", "yesterday", "this_week", "last_week", "this_month", "last_month"]),
    db: AsyncSession = Depends(get_db)
):
    """
    Chi tiết doanh thu theo từng gói cụ thể
    """
    try:
        times = get_time_ranges()
        
        # Chọn khoảng thời gian
        period_map = {
            'today': (times['today_start'], times['now']),
            'yesterday': (times['yesterday_start'], times['today_start']),
            'this_week': (times['week_start'], times['now']),
            'last_week': (times['last_week_start'], times['week_start']),
            'this_month': (times['month_start'], times['now']),
            'last_month': (times['last_month_start'], times['month_start'])
        }
        
        start, end = period_map[period]
        
        # Query chi tiết theo từng package
        query = select(
            MyIDCustomerHistory.package_name,
            func.sum(MyIDCustomerHistory.price).label('revenue'),
            func.count(MyIDCustomerHistory.id).label('transactions'),
            func.avg(MyIDCustomerHistory.price).label('avg_price')
        ).where(
            and_(
                MyIDCustomerHistory.result == 0,
                MyIDCustomerHistory.price > 0,
                MyIDCustomerHistory.created_at >= start,
                MyIDCustomerHistory.created_at < end
            )
        ).group_by(
            MyIDCustomerHistory.package_name
        ).order_by(
            func.sum(MyIDCustomerHistory.price).desc()
        )
        
        result = await db.execute(query)
        packages = result.all()
        
        # Phân loại packages
        subscription_packages = []
        onetime_packages = []
        other_packages = []
        
        total_revenue = 0
        total_transactions = 0
        
        for pkg in packages:
            revenue = int(pkg.revenue or 0)
            transactions = int(pkg.transactions or 0)
            avg_price = round(float(pkg.avg_price or 0), 2)
            
            total_revenue += revenue
            total_transactions += transactions
            
            package_data = {
                "package_name": pkg.package_name,
                "revenue": revenue,
                "transactions": transactions,
                "avg_price": avg_price,
                "currency": "MMK"
            }
            
            if pkg.package_name in SUBSCRIPTION_PACKAGES:
                subscription_packages.append(package_data)
            elif pkg.package_name in ONETIME_PACKAGES:
                onetime_packages.append(package_data)
            else:
                other_packages.append(package_data)
        
        return {
            "success": True,
            "period": period,
            "start_date": start.strftime("%Y-%m-%d %H:%M:%S"),
            "end_date": end.strftime("%Y-%m-%d %H:%M:%S"),
            "timestamp": times['now'].isoformat(),
            "summary": {
                "total_revenue": total_revenue,
                "total_transactions": total_transactions,
                "currency": "MMK"
            },
            "data": {
                "subscription": {
                    "packages": subscription_packages,
                    "total_revenue": sum(p['revenue'] for p in subscription_packages),
                    "total_transactions": sum(p['transactions'] for p in subscription_packages)
                },
                "one_time": {
                    "packages": onetime_packages,
                    "total_revenue": sum(p['revenue'] for p in onetime_packages),
                    "total_transactions": sum(p['transactions'] for p in onetime_packages)
                },
                "other": {
                    "packages": other_packages,
                    "total_revenue": sum(p['revenue'] for p in other_packages),
                    "total_transactions": sum(p['transactions'] for p in other_packages)
                }
            }
        }
        
    except Exception as e:
        logger.error(f"Error in revenue by package detail: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/revenue/trends")
async def get_revenue_trends(
    days: int = Query(7, ge=1, le=90, description="Number of days to show"),
    db: AsyncSession = Depends(get_db)
):
    """
    Xu hướng doanh thu theo ngày (dùng để vẽ biểu đồ)
    """
    try:
        times = get_time_ranges()
        end_date = times['now']
        start_date = times['today_start'] - timedelta(days=days)
        
        # Query doanh thu theo ngày
        query = select(
            func.date(MyIDCustomerHistory.created_at).label('date'),
            func.sum(MyIDCustomerHistory.price).label('revenue'),
            func.count(MyIDCustomerHistory.id).label('transactions')
        ).where(
            and_(
                MyIDCustomerHistory.result == 0,
                MyIDCustomerHistory.price > 0,
                MyIDCustomerHistory.created_at >= start_date,
                MyIDCustomerHistory.created_at < end_date
            )
        ).group_by(
            func.date(MyIDCustomerHistory.created_at)
        ).order_by(
            func.date(MyIDCustomerHistory.created_at)
        )
        
        result = await db.execute(query)
        daily_data = result.all()
        
        # Format data cho chart
        trends = []
        for row in daily_data:
            revenue = int(row.revenue or 0)
            transactions = int(row.transactions or 0)
            trends.append({
                "date": row.date.strftime("%Y-%m-%d"),
                "revenue": revenue,
                "transactions": transactions,
                "avg_per_transaction": round(revenue / max(transactions, 1), 2)
            })
        
        total_revenue = sum(d['revenue'] for d in trends)
        total_transactions = sum(d['transactions'] for d in trends)
        
        return {
            "success": True,
            "period": {
                "start": start_date.strftime("%Y-%m-%d"),
                "end": end_date.strftime("%Y-%m-%d"),
                "days": days
            },
            "timestamp": times['now'].isoformat(),
            "data": trends,
            "summary": {
                "total_revenue": total_revenue,
                "total_transactions": total_transactions,
                "avg_daily_revenue": round(total_revenue / max(len(trends), 1), 2),
                "currency": "MMK"
            }
        }
        
    except Exception as e:
        logger.error(f"Error in revenue trends: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/revenue/transactions/summary")
async def get_transaction_summary(
    db: AsyncSession = Depends(get_db),
    action: Optional[str] = Query(None, description="Filter by action"),
    status: Optional[int] = Query(None, description="Filter by result (0=success, !=0=failure)"),
    package: Optional[str] = Query(None, description="Filter by package name"),
    start_date: Optional[datetime] = Query(None, description="Start date (YYYY-MM-DD)"),
    end_date: Optional[datetime] = Query(None, description="End date (YYYY-MM-DD)")
):
    """
    ✅ Thống kê tổng quan giao dịch:
      - Lấy action & package từ DB (động)
      - Hỗ trợ lọc theo action, package, status, ngày
      - Xử lý trường hợp start_date == end_date
    """
    try:
        # ====== 1. Lấy danh sách action và package động ======
        action_query = await db.execute(
            select(distinct(MyIDCustomerHistory.action)).where(MyIDCustomerHistory.action.isnot(None))
        )
        available_actions = [a[0] for a in action_query.fetchall() if a[0]]

        package_query = await db.execute(
            select(distinct(MyIDCustomerHistory.package_name))
        )
        available_packages = [p[0] for p in package_query.fetchall() if p[0]]

        # ====== 2. Chuẩn hóa khoảng thời gian ======
        # Nếu chỉ chọn start_date mà không có end_date → lấy hết từ ngày đó tới hiện tại
        # Nếu chọn cả 2 mà bằng nhau → lấy full ngày đó (00:00 → 23:59)
        conditions = []

        if start_date and end_date:
            if start_date.date() == end_date.date():
                start_dt = datetime.combine(start_date.date(), datetime.min.time())
                end_dt = datetime.combine(end_date.date(), datetime.max.time())
            else:
                start_dt, end_dt = start_date, end_date
            conditions.append(MyIDCustomerHistory.created_at.between(start_dt, end_dt))
        elif start_date:
            conditions.append(MyIDCustomerHistory.created_at >= start_date)
        elif end_date:
            conditions.append(MyIDCustomerHistory.created_at <= end_date)

        # ====== 3. Áp dụng filter khác ======
        if action:
            conditions.append(MyIDCustomerHistory.action == action)

        if status is not None:
            conditions.append(MyIDCustomerHistory.result == status)

        if package:
            conditions.append(MyIDCustomerHistory.package_name == package)

        # ====== 4. Query tổng hợp theo action ======
        query = select(
            MyIDCustomerHistory.action.label("action"),
            func.count(MyIDCustomerHistory.id).label("total"),
            func.sum(case((MyIDCustomerHistory.result == 0, 1), else_=0)).label("success_count"),
            func.sum(case((MyIDCustomerHistory.result != 0, 1), else_=0)).label("fail_count")
        ).group_by(MyIDCustomerHistory.action)

        if conditions:
            query = query.where(and_(*conditions))

        result = await db.execute(query)
        rows = result.all()

        # ====== 5. Format dữ liệu trả về ======
        data = []
        total_all = success_all = fail_all = 0

        for row in rows:
            total = int(row.total or 0)
            success = int(row.success_count or 0)
            fail = int(row.fail_count or 0)
            success_rate = round(success / total * 100, 2) if total > 0 else 0
            fail_rate = round(fail / total * 100, 2) if total > 0 else 0

            data.append({
                "action": row.action or "unknown",
                "total": total,
                "success": success,
                "fail": fail,
                "success_rate": success_rate,
                "fail_rate": fail_rate
            })

            total_all += total
            success_all += success
            fail_all += fail

        total_success_rate = round(success_all / total_all * 100, 2) if total_all > 0 else 0
        total_fail_rate = round(fail_all / total_all * 100, 2) if total_all > 0 else 0

        # ====== 6. Trả kết quả ======
        return {
            "success": True,
            "filters": {
                "action": action,
                "status": status,
                "package": package,
                "start_date": start_date.isoformat() if start_date else None,
                "end_date": end_date.isoformat() if end_date else None
            },
            "available_values": {
                "actions": available_actions,
                "packages": available_packages
            },
            "summary": {
                "total_all": total_all,
                "success_all": success_all,
                "fail_all": fail_all,
                "success_rate": total_success_rate,
                "fail_rate": total_fail_rate
            },
            "data": data
        }

    except Exception as e:
        logger.error(f"Error in transaction summary: {e}")
        raise HTTPException(status_code=500, detail=str(e))