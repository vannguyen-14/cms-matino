# models/popup_announcement.py

from sqlalchemy import (
    Column,
    Integer,
    String,
    Text,
    Boolean,
    DateTime,
    func
)
from database import Base


class PopupAnnouncement(Base):
    __tablename__ = "popup_announcement"

    id = Column(Integer, primary_key=True, autoincrement=True)

    # enable / disable popup
    is_show = Column(Boolean, nullable=False, default=False)

    # titles
    title_en = Column(String(255), nullable=True)
    title_my = Column(String(255), nullable=True)

    # content
    content_en = Column(Text, nullable=True)
    content_my = Column(Text, nullable=True)

    # winners (JSON string)
    winner_week_json = Column(Text, nullable=True)
    winner_month_json = Column(Text, nullable=True)

    updated_at = Column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now()
    )
