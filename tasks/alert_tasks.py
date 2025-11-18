# tasks/alert_tasks.py
from datetime import datetime, timedelta, timezone
from database import get_db
from services.revenue_data_service import get_revenue_data
from services.email_service import send_revenue_alert
from config_sys import settings
from logging_config import get_module_logger
import traceback

logger = get_module_logger(__name__)
MYANMAR_TZ = timezone(timedelta(hours=6, minutes=30))

async def send_scheduled_alert():
    """
    Task gửi email alert theo lịch
    Được gọi bởi APScheduler
    """
    logger.info("="*60)
    logger.info("🔔 SCHEDULED ALERT TRIGGERED")
    logger.info("="*60)
    
    try:
        now = datetime.now(MYANMAR_TZ)
        alert_time = now.strftime("%H:%M")
        
        logger.info(f"⏰ Alert time: {alert_time}")
        logger.info(f"📧 Recipients: {settings.email_list}")
        
        # Lấy dữ liệu doanh thu
        async for db in get_db():
            logger.info("📊 Collecting revenue data...")
            data = await get_revenue_data(db)
            
            logger.info(f"💰 Total Revenue: {data.get('total_revenue')} MMK")
            logger.info(f"👥 Active Users: {data.get('total_users')}")
            logger.info(f"📈 Transactions: {data.get('total_transactions')}")
            
            # Gửi email
            logger.info("📤 Sending email...")
            success = await send_revenue_alert(
                recipients=settings.email_list,
                data=data,
                alert_time=alert_time
            )
            
            if success:
                logger.info(f"✅ Alert sent successfully to {len(settings.email_list)} recipients")
            else:
                logger.error("❌ Failed to send alert email")
            
            break  # Chỉ lấy 1 session
            
    except Exception as e:
        logger.error(f"❌ Error in scheduled alert: {str(e)}")
        logger.error(traceback.format_exc())
    
    logger.info("="*60)