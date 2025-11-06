from sqlalchemy import Column, BigInteger, String, Enum, DateTime, Text
from datetime import datetime
from database import Base

class MyIDRetryQueueList(Base):
    __tablename__ = "myid_retry_queue_list"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    msisdn = Column(String(20), nullable=False)
    package_name = Column(String(50), nullable=False)
    original_transaction_id = Column(String(100))
    source = Column(Enum("manual", "customer_history", "retry_failed"), default="manual")
    create_date = Column(DateTime, default=datetime.utcnow)
    status = Column(Enum("pending", "processing"), default="pending")
    retry_by = Column(String(100))
    note = Column(Text)
