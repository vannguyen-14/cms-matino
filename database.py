# database.py
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.orm import sessionmaker, declarative_base

# DB_URL = "mysql+aiomysql://root:@localhost:3306/super_matino"
# DB_URL = "mysql+aiomysql://nguyen:Metatek99%401@192.168.1.41:3306/super_matino"
DB_URL = "mysql+aiomysql://nguyen:EgH8%40BdGkE7k7pk@43.231.65.179:3306/super_matino"

# ⚡ Thêm pool_pre_ping & pool_recycle để tránh connection chết
engine = create_async_engine(
    DB_URL,
    echo=False,
    pool_size=5,
    max_overflow=10,
    pool_recycle=1800,       # tái chế connection mỗi 30 phút
    pool_pre_ping=True,      # kiểm tra connection trước khi dùng
    pool_timeout=30,         # tránh treo vô hạn khi pool bận
)

AsyncSessionLocal = sessionmaker(
    bind=engine,
    expire_on_commit=False,
    class_=AsyncSession,
    autoflush=False,
    autocommit=False,
    future=True              # đảm bảo tương thích SQLAlchemy 2.x
)

Base = declarative_base()

# from utils.launch_filter import apply_launch_filter
# from models.myid_models import MyIDCustomer, MyIDCustomerHistory, MyIDCustomerCancel

# TARGET_MODELS = {
#     MyIDCustomer: "create_date",
#     MyIDCustomerHistory: "created_at",
#     MyIDCustomerCancel: "cancel_date",
# }

# apply_launch_filter(AsyncSession, TARGET_MODELS)

# Dependency
async def get_db():
    async with AsyncSessionLocal() as session:
        try:
            yield session
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()