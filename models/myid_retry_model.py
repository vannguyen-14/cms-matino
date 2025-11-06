# models/myid_retry_models.py
from sqlalchemy import Column, BigInteger, String, DateTime, Integer, Text
from sqlalchemy.sql import func
from database import Base
from datetime import datetime


class MyIDRetrySuccess(Base):
    """Bảng lưu retry thành công"""
    __tablename__ = "myid_retry_success"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    msisdn = Column(String(20), nullable=False, index=True, comment="Số điện thoại")
    package_name = Column(String(30), nullable=False, comment="Tên gói")
    original_transaction_id = Column(String(100), nullable=True, comment="Transaction ID lần đăng ký đầu")
    retry_transaction_id = Column(String(100), nullable=True, comment="Transaction ID lần retry")
    retry_datetime = Column(DateTime, nullable=False, default=datetime.now, comment="Thời gian retry")
    original_failed_datetime = Column(DateTime, nullable=True, comment="Thời gian failed ban đầu")
    retry_by = Column(String(50), nullable=True, comment="CMS user thực hiện retry")
    mps_code = Column(String(10), nullable=True, comment="Mã response từ MPS")
    mps_message = Column(String(255), nullable=True, comment="Message từ MPS")
    note = Column(Text, nullable=True, comment="Ghi chú")
    created_at = Column(DateTime, server_default=func.now())


class MyIDRetryFailed(Base):
    """Bảng lưu retry thất bại"""
    __tablename__ = "myid_retry_failed"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    msisdn = Column(String(20), nullable=False, index=True, comment="Số điện thoại")
    package_name = Column(String(30), nullable=False, comment="Tên gói")
    original_transaction_id = Column(String(100), nullable=True, comment="Transaction ID lần đăng ký đầu")
    retry_transaction_id = Column(String(100), nullable=True, comment="Transaction ID lần retry")
    retry_datetime = Column(DateTime, nullable=False, default=datetime.now, comment="Thời gian retry")
    original_failed_datetime = Column(DateTime, nullable=True, comment="Thời gian failed ban đầu")
    retry_count = Column(Integer, default=1, comment="Số lần đã retry")
    retry_by = Column(String(50), nullable=True, comment="CMS user thực hiện retry")
    mps_code = Column(String(10), nullable=True, comment="Mã lỗi từ MPS")
    mps_message = Column(String(255), nullable=True, comment="Message lỗi từ MPS")
    last_error = Column(Text, nullable=True, comment="Lỗi cuối cùng")
    note = Column(Text, nullable=True, comment="Ghi chú")
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())