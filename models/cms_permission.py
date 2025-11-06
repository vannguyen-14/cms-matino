from sqlalchemy import Column, String, BigInteger, TIMESTAMP, text
from database import Base

class CMSPermission(Base):
    __tablename__ = "cms_permissions"

    id = Column(BigInteger, primary_key=True, index=True, autoincrement=True)
    code = Column(String(100), unique=True, nullable=False)
    description = Column(String(255))
    created_at = Column(TIMESTAMP, server_default=text("CURRENT_TIMESTAMP"))
