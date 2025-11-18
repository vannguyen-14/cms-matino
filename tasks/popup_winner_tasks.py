# tasks/popup_winner_tasks.py

import json
from datetime import datetime, timedelta
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select

from models.models import LeaderboardHistory, GameStatement, User
from models.popup_announcement import PopupAnnouncement


# ----- Prize mapping theo T&C (weekly) -----
WEEKLY_PRIZES = {
    1: 10000,
    2: 8000,
    3: 7000,
    4: 4500,
    5: 2000,
    6: 1500,
    7: 1000,
    8: 700,
    9: 500,
    10: 300
}

MONTHLY_PRIZES = {
    1: 1000000,
    2: 500000,
    3: 300000,
    4: 200000,
    5: 100000,
    6: 50000,
    7: 40000,
    8: 30000,
    9: 20000,
    10: 10000
}

async def generate_weekly_winner(db: AsyncSession):
    """
    Cron job – tạo danh sách winner tuần trước.
    Ghi vào popup_announcement.winner_week_json.
    """

    # -----------------------------------------------------
    # 1. Xác định ngày Chủ Nhật tuần trước
    # -----------------------------------------------------
    today = datetime.utcnow().date()
    weekday = today.weekday()            # Monday=0 ... Sunday=6
    last_sunday = today - timedelta(days=weekday + 1)

    # -----------------------------------------------------
    # 2. Query leaderboard weekly snapshot
    # -----------------------------------------------------
    q = select(
        LeaderboardHistory.rank,
        LeaderboardHistory.user_id,
        LeaderboardHistory.scores,
        GameStatement.statement_json,
        User.msisdn
    ).join(User, User.id == LeaderboardHistory.user_id)\
     .outerjoin(GameStatement, GameStatement.user_id == LeaderboardHistory.user_id)\
     .where(
         LeaderboardHistory.period == "weekly",
         LeaderboardHistory.date == last_sunday
     ).order_by(LeaderboardHistory.rank)\
     .limit(10)

    res = await db.execute(q)
    rows = res.all()

    winners = []

    for row in rows:
        rank = row.rank
        statement = json.loads(row.statement_json or "{}")

        winners.append({
            "rank": rank,
            "user_id": row.user_id,
            "name": statement.get("name", "Player"),
            "avatar": statement.get("avatar", 0),
            "msisdn": row.msisdn,
            "scores": row.scores,
            "prize": WEEKLY_PRIZES.get(rank, 0)
        })

    # -----------------------------------------------------
    # 3. Update popup_announcement
    # -----------------------------------------------------
    p = await db.execute(select(PopupAnnouncement).limit(1))
    popup = p.scalar()

    if not popup:
        raise Exception("popup_announcement record not found")

    popup.winner_week_json = json.dumps(winners)

    await db.commit()
    await db.refresh(popup)

    return winners

async def generate_monthly_winner(db: AsyncSession):
    """
    Cron job – tạo danh sách winner tháng trước.
    Ghi vào popup_announcement.winner_month_json.
    """

    # -----------------------------------------------------
    # 1. Xác định ngày cuối tháng trước
    # -----------------------------------------------------
    today = datetime.utcnow().date()
    first_day_this_month = today.replace(day=1)
    last_month_last_day = first_day_this_month - timedelta(days=1)

    # date_q = await db.execute(
    #     select(LeaderboardHistory.date)
    #     .where(LeaderboardHistory.period == "monthly")
    #     .order_by(LeaderboardHistory.date.desc())
    #     .limit(1)
    # )
    # last_month_last_day = date_q.scalar()

    # -----------------------------------------------------
    # 2. Query leaderboard monthly snapshot
    # -----------------------------------------------------
    q = select(
        LeaderboardHistory.rank,
        LeaderboardHistory.user_id,
        LeaderboardHistory.scores,
        GameStatement.statement_json,
        User.msisdn
    ).join(User, User.id == LeaderboardHistory.user_id) \
     .outerjoin(GameStatement, GameStatement.user_id == LeaderboardHistory.user_id) \
     .where(
         LeaderboardHistory.period == "monthly",
         LeaderboardHistory.date == last_month_last_day
     ).order_by(LeaderboardHistory.rank) \
     .limit(10)

    res = await db.execute(q)
    rows = res.all()

    winners = []

    for row in rows:
        rank = row.rank
        statement = json.loads(row.statement_json or "{}")

        winners.append({
            "rank": rank,
            "user_id": row.user_id,
            "name": statement.get("name", "Player"),
            "avatar": statement.get("avatar", 0),
            "msisdn": row.msisdn,
            "scores": row.scores,
            "prize": MONTHLY_PRIZES.get(rank, 0)
        })

    # -----------------------------------------------------
    # 3. Update popup_announcement
    # -----------------------------------------------------
    p = await db.execute(select(PopupAnnouncement).limit(1))
    popup = p.scalar()

    if not popup:
        raise Exception("popup_announcement record not found")

    popup.winner_month_json = json.dumps(winners)

    await db.commit()
    await db.refresh(popup)

    return winners