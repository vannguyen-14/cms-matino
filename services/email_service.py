# services/email_service.py
from fastapi_mail import FastMail, MessageSchema, ConnectionConfig, MessageType
from typing import List, Dict, Any
from config_sys import settings
from jinja2 import Template
from pathlib import Path
import logging

logger = logging.getLogger(__name__)

# Email Configuration
conf = ConnectionConfig(
    MAIL_USERNAME=settings.SMTP_USER,
    MAIL_PASSWORD=settings.SMTP_PASSWORD,
    MAIL_FROM=settings.SMTP_FROM,
    MAIL_PORT=settings.SMTP_PORT,
    MAIL_SERVER=settings.SMTP_HOST,
    MAIL_FROM_NAME=settings.SMTP_FROM_NAME,
    MAIL_STARTTLS=True,
    MAIL_SSL_TLS=False,
    USE_CREDENTIALS=True,
    VALIDATE_CERTS=True
)

fm = FastMail(conf)

async def send_revenue_alert(
    recipients: List[str],
    data: Dict[str, Any],
    alert_time: str
) -> bool:
    """
    Gửi email alert doanh thu
    
    Args:
        recipients: Danh sách email nhận
        data: Dữ liệu doanh thu
        alert_time: Thời điểm alert (VD: "00:30", "06:30")
    
    Returns:
        True nếu gửi thành công
    """
    try:
        # Load template
        template_path = Path("templates/email/revenue_alert.html")
        
        if template_path.exists():
            with open(template_path, "r", encoding="utf-8") as f:
                template_content = f.read()
        else:
            # Fallback template nếu file không tồn tại
            template_content = get_default_template()
        
        # Render template
        template = Template(template_content)
        html_body = template.render(
            alert_time=alert_time,
            **data
        )
        
        # Tạo message
        message = MessageSchema(
            subject=f"🎮 Hero Saga Revenue Alert - {alert_time}",
            recipients=recipients,
            body=html_body,
            subtype=MessageType.html
        )
        
        # Gửi email
        await fm.send_message(message)
        logger.info(f"✅ Email sent to {len(recipients)} recipients at {alert_time}")
        return True
        
    except Exception as e:
        logger.error(f"❌ Email send failed: {str(e)}")
        return False


def get_default_template() -> str:
    """Template HTML mặc định"""
    return """
    <!DOCTYPE html>
    <html>
    <head>
        <meta charset="UTF-8">
        <style>
            body { font-family: Arial, sans-serif; background: #f4f4f4; padding: 20px; }
            .container { background: white; padding: 30px; border-radius: 10px; max-width: 800px; margin: 0 auto; }
            .header { background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); color: white; padding: 20px; border-radius: 8px; text-align: center; }
            .stats { display: grid; grid-template-columns: repeat(3, 1fr); gap: 15px; margin: 20px 0; }
            .stat-card { background: #f8f9fa; padding: 15px; border-radius: 8px; text-align: center; }
            .stat-value { font-size: 24px; font-weight: bold; color: #667eea; }
            .stat-label { color: #666; margin-top: 5px; }
            .section { margin: 20px 0; padding: 15px; background: #f8f9fa; border-radius: 8px; }
            .footer { text-align: center; color: #999; margin-top: 30px; font-size: 12px; }
        </style>
    </head>
    <body>
        <div class="container">
            <div class="header">
                <h1>🎮 Hero Saga Revenue Alert</h1>
                <p>Alert Time: {{ alert_time }}</p>
            </div>
            
            <div class="stats">
                <div class="stat-card">
                    <div class="stat-value">{{ total_revenue | default('N/A') }}</div>
                    <div class="stat-label">Total Revenue (MMK)</div>
                </div>
                <div class="stat-card">
                    <div class="stat-value">{{ total_users | default('N/A') }}</div>
                    <div class="stat-label">Active Users</div>
                </div>
                <div class="stat-card">
                    <div class="stat-value">{{ total_transactions | default('N/A') }}</div>
                    <div class="stat-label">Transactions</div>
                </div>
            </div>
            
            <div class="section">
                <h3>📊 Revenue Breakdown</h3>
                <p><strong>Subscription Revenue:</strong> {{ subscription_revenue | default('0') }} MMK</p>
                <p><strong>Shop Revenue:</strong> {{ shop_revenue | default('0') }} MMK</p>
                <p><strong>In-Game Purchase:</strong> {{ ingame_revenue | default('0') }} MMK</p>
            </div>
            
            <div class="section">
                <h3>🎯 System Status</h3>
                <p><strong>Status:</strong> {{ system_status | default('✅ Healthy') }}</p>
                <p><strong>Active Subscriptions:</strong> {{ active_subscriptions | default('N/A') }}</p>
                <p><strong>New Registrations Today:</strong> {{ new_users_today | default('N/A') }}</p>
            </div>
            
            <div class="footer">
                <p>Hero Saga Alert System | Generated at {{ alert_time }}</p>
                <p>This is an automated message. Please do not reply.</p>
            </div>
        </div>
    </body>
    </html>
    """