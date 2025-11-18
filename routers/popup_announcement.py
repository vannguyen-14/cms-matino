# routers/popup_announcement.py

from fastapi import APIRouter, Depends, Query, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
import json

from database import get_db
from models.popup_announcement import PopupAnnouncement
from schemas.popup_announcement import (
    PopupAnnouncementBase,
    PopupAnnouncementResponse,
    PopupAnnouncementAdminUpdate,
    WinnerItem
)

router = APIRouter()


# ============================================================
# FE API - Lấy popup cho người dùng
# GET /game/popup?lang=en|my
# ============================================================
@router.get("/game/popup", response_model=PopupAnnouncementResponse)
async def get_popup(
    lang: str = Query("en", regex="^(en|my)$"),
    db: AsyncSession = Depends(get_db)
):
    """
    FE API - Lấy popup announcement theo lang.
    Nếu is_show = False → FE sẽ không hiển thị popup.
    """

    result = await db.execute(select(PopupAnnouncement).limit(1))
    popup: PopupAnnouncement = result.scalar()

    if not popup or not popup.is_show:
        # Không hiển thị popup
        return PopupAnnouncementResponse(is_show=False)

    # Lấy content theo ngôn ngữ
    title = popup.title_my if lang == "my" else popup.title_en
    content = popup.content_my if lang == "my" else popup.content_en

    # Parse JSON winners
    try:
        winner_week = json.loads(popup.winner_week_json or "[]")
    except:
        winner_week = []

    try:
        winner_month = json.loads(popup.winner_month_json or "[]")
    except:
        winner_month = []

    return PopupAnnouncementResponse(
        is_show=True,
        title=title,
        content=content,
        winner_week=[WinnerItem(**w) for w in winner_week],
        winner_month=[WinnerItem(**w) for w in winner_month]
    )


# ============================================================
# CMS API - Get /admin/popup
# ============================================================
@router.get("/admin/popup", response_model=PopupAnnouncementBase)
async def admin_get_popup(db: AsyncSession = Depends(get_db)):
    """
    CMS API - Lấy thông tin popup hiện tại.
    """

    result = await db.execute(select(PopupAnnouncement).limit(1))
    popup = result.scalar()

    if not popup:
        raise HTTPException(status_code=404, detail="Popup announcement not found")

    return popup


# ============================================================
# CMS API - POST /admin/popup (update)
# ============================================================
@router.post("/admin/popup", response_model=PopupAnnouncementBase)
async def admin_update_popup(
    data: PopupAnnouncementAdminUpdate,
    db: AsyncSession = Depends(get_db)
):
    """
    CMS API - Update popup announcement:
    - is_show
    - title_en / title_my
    - content_en / content_my

    ❌ KHÔNG cho phép chỉnh winner_week_json / winner_month_json.
      (BE sẽ tự set winners qua cron script)
    """

    result = await db.execute(select(PopupAnnouncement).limit(1))
    popup = result.scalar()

    if not popup:
        raise HTTPException(status_code=404, detail="Popup announcement not found")

    # Update fields
    if data.is_show is not None:
        popup.is_show = data.is_show

    if data.title_en is not None:
        popup.title_en = data.title_en

    if data.title_my is not None:
        popup.title_my = data.title_my

    if data.content_en is not None:
        popup.content_en = data.content_en

    if data.content_my is not None:
        popup.content_my = data.content_my

    await db.commit()
    await db.refresh(popup)

    return popup

@router.get("/debug/gameplay")
async def debug_gameplay(db: AsyncSession = Depends(get_db)):
    from models.models import GameplayHistory
    cols = GameplayHistory.__table__.columns.keys()
    return {"columns": list(cols)}
