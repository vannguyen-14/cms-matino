from sqlalchemy import Column, String, BigInteger, DateTime, func, Text
from database import Base

class CMSAccount(Base):
    __tablename__ = "cms_accounts"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    username = Column(String(100), unique=True, nullable=False)
    email = Column(String(191), unique=True)
    password_hash = Column(String(255), nullable=False)
    display_name = Column(String(100), nullable=False)
    permissions = Column(Text, nullable=True)  # Lưu JSON string
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now(), server_default=func.now())
