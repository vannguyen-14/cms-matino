# main.py - Updated with Alert System
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from routers import (
    spin, leaderboard, shop, bonus_router, 
    dashboard, subscriptions_router, 
    customer_history_router, customer_cancellations_router,
    gameplay_history, admin_leaderboard, revenue_reports,
    cms_auth_router, user_statement, system_config, myid_retry_router,
    alert_revenue, popup_announcement  # ← THÊM MỚI
)
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger
from datetime import datetime, timedelta, timezone
from database import get_db
from tasks.leaderboard_etl import snapshot_leaderboard
from tasks.alert_tasks import send_scheduled_alert  # ← THÊM MỚI
from logging_config import setup_logging, shutdown_logging, get_module_logger
from config_sys import settings
import traceback
from routers.myid_retry_queue import worker, retry_queue, MAX_CONCURRENT
import asyncio
from tasks.popup_winner_tasks import generate_weekly_winner, generate_monthly_winner

# Setup logging với daily folder rotation
current_folder = setup_logging()
logger = get_module_logger(__name__)

MYANMAR_TZ = timezone(timedelta(hours=6, minutes=30))

app = FastAPI(
    title="Hero Saga API",
    description="Game API with Alert System",
    version="2.6.0"  # ← TĂNG VERSION
)

# ====== CORS middleware ======
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ====== Middleware to log requests ======
@app.middleware("http")
async def log_requests(request: Request, call_next):
    """Log requests to module-specific files in herosaga.log/"""
    start_time = datetime.now()
    
    # Xác định logger dựa trên path
    path = str(request.url.path)
    route_logger = logger
    
    if "/spin" in path:
        route_logger = get_module_logger("routers.spin")
    elif "/leaderboard" in path:
        route_logger = get_module_logger("routers.leaderboard")
    elif "/shop" in path:
        route_logger = get_module_logger("routers.shop")
    elif "/dashboard" in path:
        route_logger = get_module_logger("routers.dashboard")
    elif "/gameplay" in path:
        route_logger = get_module_logger("routers.gameplay_history")
    elif "/subscription" in path:
        route_logger = get_module_logger("routers.subscriptions_router")
    elif "/customer-history" in path:
        route_logger = get_module_logger("routers.customer_history_router")
    elif "/revenue" in path:
        route_logger = get_module_logger("routers.revenue_reports")
    elif "/auth" in path or "/login" in path:
        route_logger = get_module_logger("routers.cms_auth_router")
    elif "/myid" in path:
        route_logger = get_module_logger("myid")
    elif "/alert" in path:  # ← THÊM MỚI
        route_logger = get_module_logger("routers.alert_revenue")
    
    # Log request
    route_logger.info(f"REQUEST: {request.method} {path}")
    route_logger.info(f"Client: {request.client.host if request.client else 'unknown'}")
    
    try:
        response = await call_next(request)
        process_time = (datetime.now() - start_time).total_seconds()
        route_logger.info(f"RESPONSE: {response.status_code} - {process_time:.3f}s")
        return response
    except Exception as e:
        process_time = (datetime.now() - start_time).total_seconds()
        route_logger.error(f"ERROR: {request.method} {path}")
        route_logger.error(f"Error: {str(e)}")
        route_logger.error(f"Traceback: {traceback.format_exc()}")
        route_logger.error(f"Time: {process_time:.3f}s")
        raise

# ====== Include routers ======
app.include_router(spin.router, prefix="/herosaga")
app.include_router(leaderboard.router, prefix="/herosaga")
app.include_router(shop.router, prefix="/herosaga")
app.include_router(dashboard.router, prefix="/herosaga")
app.include_router(gameplay_history.router, prefix="/herosaga")
app.include_router(bonus_router.router)
app.include_router(subscriptions_router.router, prefix="/herosaga")
app.include_router(customer_history_router.router, prefix="/herosaga")
app.include_router(customer_cancellations_router.router, prefix="/herosaga")
app.include_router(admin_leaderboard.router, prefix="/herosaga", tags=["admin"])
app.include_router(revenue_reports.router, prefix="/herosaga")
app.include_router(cms_auth_router.router)
app.include_router(user_statement.router, prefix="/herosaga", tags=["UserStatement"])
app.include_router(system_config.router)
app.include_router(myid_retry_router.router)
app.include_router(alert_revenue.router, prefix="/herosaga")  # ← THÊM MỚI
app.include_router(popup_announcement.router, prefix="/herosaga")  # ← THÊM MỚI

# ====== Health check ======
@app.get("/api/health")
def health_check():
    logger.info("Health check requested")
    return {
        "status": "healthy",
        "services": ["game", "myid", "shop", "dashboard", "gameplay", "revenue", "alert"],  # ← THÊM alert
        "version": "2.6.0",
        "logging": {
            "mode": "daily-folder-rotation",
            "current_folder": "herosaga.log/",
            "rotation": "midnight with compression"
        },
        "alert": {
            "enabled": True,
            "schedule": [f"{h:02d}:{settings.ALERT_MINUTE:02d}" for h in settings.alert_hours_list],
            "recipients": len(settings.email_list)
        }
    }

@app.get("/api/server-timestamp")
def server_timestamp():
    now = datetime.now(MYANMAR_TZ)
    logger.info(f"Server timestamp: {now.isoformat()}")
    return {
        "timestamp": int(now.timestamp()),
        "datetime": now.isoformat()
    }

# ====== Scheduler for leaderboard snapshots + ALERT ======
scheduler = AsyncIOScheduler(timezone=MYANMAR_TZ)
scheduler_logger = get_module_logger("apscheduler")

async def snapshot_job(period: str):
    task_logger = get_module_logger("tasks.leaderboard_etl")
    task_logger.info(f"Starting {period} snapshot")
    try:
        async for db in get_db():
            await snapshot_leaderboard(db, period)
        task_logger.info(f"Completed {period} snapshot")
    except Exception as e:
        task_logger.error(f"Error in {period} snapshot: {str(e)}")
        task_logger.error(traceback.format_exc())
        
async def weekly_winner_job():
    task_logger = get_module_logger("tasks.popup_winner_tasks")
    task_logger.info("Starting weekly winner generation")

    try:
        async for db in get_db():
            await generate_weekly_winner(db)
        task_logger.info("Completed weekly winner generation")
    except Exception as e:
        task_logger.error(f"Error generating weekly winner: {str(e)}")
        task_logger.error(traceback.format_exc())

async def monthly_winner_job():
    task_logger = get_module_logger("tasks.popup_winner_tasks")
    task_logger.info("Starting MONTHLY winner generation")

    try:
        async for db in get_db():
            await generate_monthly_winner(db)
        task_logger.info("Completed MONTHLY winner generation")
    except Exception as e:
        task_logger.error(f"Error generating monthly winner: {str(e)}")
        task_logger.error(traceback.format_exc())
        
        
# Leaderboard jobs
scheduler.add_job(snapshot_job, CronTrigger(hour=0, minute=5), args=["daily"])
scheduler.add_job(snapshot_job, CronTrigger(day_of_week="mon", hour=0, minute=10), args=["weekly"])
scheduler.add_job(snapshot_job, CronTrigger(day=1, hour=0, minute=20), args=["monthly"])
scheduler.add_job(weekly_winner_job, CronTrigger(day_of_week="mon", hour=0, minute=20))
scheduler.add_job(monthly_winner_job, CronTrigger(day=1, hour=0, minute=30))

# ← THÊM ALERT JOBS
alert_logger = get_module_logger("tasks.alert_tasks")
for hour in settings.alert_hours_list:
    scheduler.add_job(
        send_scheduled_alert,
        CronTrigger(hour=hour, minute=settings.ALERT_MINUTE),
        id=f"alert_{hour:02d}:{settings.ALERT_MINUTE:02d}",
        name=f"Revenue Alert {hour:02d}:{settings.ALERT_MINUTE:02d}"
    )
    alert_logger.info(f"📧 Scheduled alert at {hour:02d}:{settings.ALERT_MINUTE:02d}")

# scheduler.add_job(send_scheduled_alert, 'interval', minutes=1)

@app.on_event("startup")
async def startup_event():
    logger.info("="*60)
    logger.info("APPLICATION STARTUP")
    logger.info("="*60)
    logger.info(f"Current log folder: {current_folder}")
    logger.info(f"Log rotation: Daily at 00:01 (compress to .tar.gz)")
    logger.info(f"Retention: 30 days")
    logger.info(f"Startup time: {datetime.now(MYANMAR_TZ).isoformat()}")
    logger.info(f"Python: {__import__('sys').version}")
    logger.info(f"Port: 8116")
    
    try:
        scheduler.start()
        scheduler_logger.info("Scheduler started")
        for job in scheduler.get_jobs():
            scheduler_logger.info(f"Job: {job.id} - Next run: {job.next_run_time}")
    except Exception as e:
        logger.error(f"Scheduler error: {str(e)}")
        logger.error(traceback.format_exc())
    
    # MyID retry workers
    for i in range(MAX_CONCURRENT):
        asyncio.create_task(worker(get_db))
    logger.info(f"🚀 Started {MAX_CONCURRENT} MyID retry workers")
    
    # Alert system info
    logger.info("="*60)
    logger.info("📧 ALERT SYSTEM INITIALIZED")
    logger.info(f"Recipients: {settings.email_list}")
    logger.info(f"Schedule: {[f'{h:02d}:{settings.ALERT_MINUTE:02d}' for h in settings.alert_hours_list]}")
    logger.info("="*60)

@app.on_event("shutdown")
async def shutdown_event():
    logger.info("="*60)
    logger.info("APPLICATION SHUTDOWN")
    logger.info("="*60)
    logger.info(f"Shutdown time: {datetime.now(MYANMAR_TZ).isoformat()}")
    
    try:
        scheduler.shutdown()
        scheduler_logger.info("Scheduler stopped")
    except Exception as e:
        logger.error(f"Error stopping scheduler: {str(e)}")
    
    # Shutdown log rotation scheduler
    shutdown_logging()
    
    logger.info("Application stopped")
    logger.info("="*60)