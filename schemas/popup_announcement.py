# schemas/popup_announcement.py
from typing import Optional, List, Any
from pydantic import BaseModel, Field


# ----------------------------------------------------
# Winner Item Response (tuần / tháng)
# ----------------------------------------------------
class WinnerItem(BaseModel):
    rank: Optional[int] = None
    user_id: int
    name: str
    avatar: int
    msisdn: str
    scores: Optional[int] = None       # weekly
    prize: Optional[int] = None
    is_random: Optional[bool] = None   # monthly


# ----------------------------------------------------
# Base schema
# ----------------------------------------------------
class PopupAnnouncementBase(BaseModel):
    is_show: bool
    title_en: Optional[str] = None
    title_my: Optional[str] = None
    content_en: Optional[str] = None
    content_my: Optional[str] = None
    winner_week_json: Optional[Any] = Field(default_factory=list)
    winner_month_json: Optional[Any] = Field(default_factory=list)

    class Config:
        from_attributes = True


# ----------------------------------------------------
# FE Response schema (đã merge theo lang)
# ----------------------------------------------------
class PopupAnnouncementResponse(BaseModel):
    is_show: bool
    title: Optional[str] = None
    content: Optional[str] = None
    winner_week: List[WinnerItem] = Field(default_factory=list)
    winner_month: List[WinnerItem] = Field(default_factory=list)


# ----------------------------------------------------
# CMS Update schema
# ----------------------------------------------------
class PopupAnnouncementAdminUpdate(BaseModel):
    is_show: Optional[bool] = None
    title_en: Optional[str] = None
    title_my: Optional[str] = None
    content_en: Optional[str] = None
    content_my: Optional[str] = None

    # Không cho phép CMS chỉnh winners
    # nên không include winner_week_json / winner_month_json
