import os
from dotenv import load_dotenv
from datetime import timedelta, timezone
from pydantic_settings import BaseSettings
from pydantic import computed_field
from typing import List

load_dotenv()

SECRET_KEY = os.getenv("SECRET_KEY")

REDIS_HOST = "localhost"
REDIS_PORT = 6381
REDIS_DB = int(os.getenv("REDIS_DB", 0))

MYANMAR_TZ = timezone(timedelta(hours=6, minutes=30))

class Settings(BaseSettings):
    # Email Settings
    SMTP_HOST: str = "smtp.gmail.com"
    SMTP_PORT: int = 587
    SMTP_USER: str
    SMTP_PASSWORD: str
    SMTP_FROM: str
    SMTP_FROM_NAME: str = "Hero Saga Alert"
    
    # Alert Recipients
    ALERT_EMAILS: str  # comma-separated
    
    # Schedule
    ALERT_HOURS: str = "0,6,12,18"
    ALERT_MINUTE: int = 30
    
    class Config:
        env_file = ".env"
        case_sensitive = True
        extra = "ignore"

    @computed_field
    @property
    def email_list(self) -> List[str]:
        return [e.strip() for e in self.ALERT_EMAILS.split(",") if e.strip()]

    @computed_field
    @property
    def alert_hours_list(self) -> List[int]:
        return [int(h.strip()) for h in self.ALERT_HOURS.split(",")]

settings = Settings()
