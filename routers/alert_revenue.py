# routers/alert_revenue.py
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from database import get_db
from services.revenue_data_service import get_revenue_data
from services.email_service import send_revenue_alert
from config_sys import settings
from datetime import datetime, timedelta, timezone
from logging_config import get_module_logger

router = APIRouter(prefix="/alert", tags=["Alert"])
logger = get_module_logger(__name__)

MYANMAR_TZ = timezone(timedelta(hours=6, minutes=30))

@router.get("/revenue")
async def get_current_revenue(db: AsyncSession = Depends(get_db)):
    """
    API lấy dữ liệu doanh thu hiện tại (không gửi email)
    """
    logger.info("📊 Fetching current revenue data...")
    data = await get_revenue_data(db)
    return {
        "success": True,
        "data": data,
        "timestamp": datetime.now(MYANMAR_TZ).isoformat()
    }

@router.post("/revenue/send")
async def send_revenue_alert_now(db: AsyncSession = Depends(get_db)):
    """
    API trigger gửi email alert doanh thu ngay lập tức
    """
    logger.info("📧 Sending revenue alert email...")
    
    try:
        # Lấy dữ liệu
        data = await get_revenue_data(db)
        
        # Gửi email
        now = datetime.now(MYANMAR_TZ)
        alert_time = now.strftime("%H:%M")
        
        success = await send_revenue_alert(
            recipients=settings.email_list,
            data=data,
            alert_time=alert_time
        )
        
        if success:
            logger.info(f"✅ Alert email sent successfully to {len(settings.email_list)} recipients")
            return {
                "success": True,
                "message": "Email sent successfully",
                "recipients": settings.email_list,
                "data": data
            }
        else:
            logger.error("❌ Failed to send alert email")
            return {
                "success": False,
                "message": "Failed to send email",
                "data": data
            }
            
    except Exception as e:
        logger.error(f"❌ Error in send_revenue_alert_now: {str(e)}")
        return {
            "success": False,
            "message": str(e)
        }

@router.get("/config")
async def get_alert_config():
    """
    Xem cấu hình alert hiện tại
    """
    return {
        "smtp_host": settings.SMTP_HOST,
        "smtp_port": settings.SMTP_PORT,
        "smtp_user": settings.SMTP_USER,
        "recipients": settings.email_list,
        "alert_hours": settings.alert_hours_list,
        "alert_minute": settings.ALERT_MINUTE,
        "schedule": [f"{h:02d}:{settings.ALERT_MINUTE:02d}" for h in settings.alert_hours_list]
    }