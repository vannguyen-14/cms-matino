# services/revenue_data_service.py
from sqlalchemy import select, func, and_
from models.myid_models import MyIDCustomerHistory
from datetime import datetime, timedelta, timezone

MYANMAR_TZ = timezone(timedelta(hours=6, minutes=30))

async def get_revenue_data(db):
    """ Lấy doanh thu từ đầu ngày đến hiện tại theo MyIDCustomerHistory """

    now = datetime.now(MYANMAR_TZ)
    today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)

    # Query tổng doanh thu hôm nay
    total_query = select(
        func.sum(MyIDCustomerHistory.price),
        func.count(MyIDCustomerHistory.id)
    ).where(
        and_(
            MyIDCustomerHistory.created_at >= today_start,
            MyIDCustomerHistory.created_at <= now,
            MyIDCustomerHistory.result == 0,
            MyIDCustomerHistory.price > 0
        )
    )

    # Query chi tiết doanh thu theo action
    detail_query = select(
        MyIDCustomerHistory.action,
        func.sum(MyIDCustomerHistory.price),
        func.count(MyIDCustomerHistory.id)
    ).where(
        and_(
            MyIDCustomerHistory.created_at >= today_start,
            MyIDCustomerHistory.created_at <= now,
            MyIDCustomerHistory.result == 0,
            MyIDCustomerHistory.price > 0
        )
    ).group_by(MyIDCustomerHistory.action)

    total_exec = await db.execute(total_query)
    detail_exec = await db.execute(detail_query)

    total_row = total_exec.first()
    detail_rows = detail_exec.all()

    detail_map = {}
    for row in detail_rows:
        action, revenue, count = row
        detail_map[action] = {
            "revenue": int(revenue or 0),
            "count": int(count or 0)
        }

    # Các action mặc định luôn phải có
    DEFAULT_ACTIONS = ["register", "renew", "one_time"]

    # Nếu action nào không có dữ liệu hôm nay → gán mặc định 0
    for act in DEFAULT_ACTIONS:
        if act not in detail_map:
            detail_map[act] = {"revenue": 0, "count": 0}

    return {
        "timestamp": now.strftime("%H:%M"),
        "total_revenue": int(total_row[0] or 0),
        "total_transactions": int(total_row[1] or 0),
        "by_action": detail_map,
        "today_start": today_start.isoformat(),
        "now": now.isoformat()
    }
