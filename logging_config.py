# logging_config.py - Fixed Daily folder rotation with proper module logging
import logging
import os
import shutil
import tarfile
from pathlib import Path
from datetime import datetime, timedelta
from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger

class DailyFolderHandler(logging.Handler):
    """Custom handler ghi log vào file trong thư mục hiện tại"""
    
    def __init__(self, base_dir: Path, module_name: str):
        super().__init__()
        self.base_dir = base_dir
        self.module_name = module_name
        self.current_folder = None
        self.current_file = None
        self._ensure_current_folder()
    
    def _ensure_current_folder(self):
        """Đảm bảo thư mục herosaga.log tồn tại"""
        self.current_folder = self.base_dir / "herosaga.log"
        self.current_folder.mkdir(parents=True, exist_ok=True)
        
        # File log của module này trong thư mục hiện tại
        log_file = self.current_folder / f"{self.module_name}.log"
        
        # Mở file ở append mode
        self.current_file = open(log_file, 'a', encoding='utf-8', buffering=1)  # Line buffering
    
    def emit(self, record):
        """Ghi log record vào file"""
        try:
            msg = self.format(record)
            self.current_file.write(msg + '\n')
            self.current_file.flush()  # Force flush
            os.fsync(self.current_file.fileno())  # Force OS write
        except Exception:
            self.handleError(record)
    
    def rotate(self):
        """Được gọi lúc nửa đêm để rotate"""
        # Đóng file hiện tại
        if self.current_file:
            self.current_file.close()
        
        # Tạo folder mới
        self._ensure_current_folder()
    
    def close(self):
        """Đóng file khi shutdown"""
        if self.current_file:
            self.current_file.close()
        super().close()


def rotate_and_compress():
    """
    Hàm được chạy lúc nửa đêm:
    1. Rename herosaga.log -> herosaga.log.YYYY-MM-DD
    2. Compress thành .tar.gz
    3. Xóa folder cũ
    4. Tạo folder herosaga.log mới
    """
    base_dir = Path("/app/logs") if os.path.exists("/app") else Path(__file__).resolve().parent / "logs"
    current_folder = base_dir / "herosaga.log"
    
    if not current_folder.exists():
        print(f"No folder to rotate: {current_folder}")
        return
    
    # Tên archive: herosaga.log.2025-11-03 (ngày hôm qua)
    yesterday = (datetime.now() - timedelta(days=1)).strftime("%Y-%m-%d")
    archive_name = f"herosaga.log.{yesterday}"
    temp_folder = base_dir / archive_name
    archive_file = base_dir / f"{archive_name}.tar.gz"
    
    try:
        print(f"Starting log rotation at {datetime.now()}")
        
        # Bước 1: Đóng tất cả file handlers để release file locks
        root_logger = logging.getLogger()
        handlers_to_rotate = []
        
        for handler in root_logger.handlers[:]:
            if isinstance(handler, DailyFolderHandler):
                handlers_to_rotate.append(handler)
        
        # Đóng tất cả handlers
        for handler in handlers_to_rotate:
            if handler.current_file and not handler.current_file.closed:
                handler.current_file.close()
        
        # Bước 2: Rename folder
        print(f"Renaming {current_folder} -> {temp_folder}")
        shutil.move(str(current_folder), str(temp_folder))
        
        # Bước 3: Compress
        print(f"Compressing to {archive_file}")
        with tarfile.open(archive_file, "w:gz") as tar:
            tar.add(temp_folder, arcname=archive_name)
        
        # Bước 4: Xóa folder tạm
        print(f"Removing temp folder {temp_folder}")
        shutil.rmtree(temp_folder)
        
        # Bước 5: Tạo folder mới và reopen handlers
        current_folder.mkdir(parents=True, exist_ok=True)
        print(f"Created new folder {current_folder}")
        
        # Reopen tất cả handlers
        for handler in handlers_to_rotate:
            handler.rotate()
        
        # Bước 6: Dọn dẹp archives cũ (giữ 30 ngày)
        cleanup_old_archives(base_dir, days=30)
        
        print(f"Log rotation completed successfully at {datetime.now()}")
        
    except Exception as e:
        print(f"Error during log rotation: {str(e)}")
        import traceback
        traceback.print_exc()


def cleanup_old_archives(base_dir: Path, days: int = 30):
    """Xóa các archive cũ hơn N ngày"""
    cutoff_date = datetime.now() - timedelta(days=days)
    
    for archive in base_dir.glob("herosaga.log.*.tar.gz"):
        try:
            # Parse date từ filename: herosaga.log.2025-11-02.tar.gz
            date_str = archive.stem.replace("herosaga.log.", "")
            archive_date = datetime.strptime(date_str, "%Y-%m-%d")
            
            if archive_date < cutoff_date:
                print(f"Deleting old archive: {archive}")
                archive.unlink()
        except Exception as e:
            print(f"Error processing archive {archive}: {e}")


# Global scheduler
_scheduler = None

def setup_logging():
    """Cấu hình logging với daily folder rotation"""
    
    # Xác định thư mục logs
    if os.path.exists("/app"):
        base_dir = Path("/app/logs")
    else:
        base_dir = Path(__file__).resolve().parent / "logs"

    # Tạo thư mục base
    base_dir.mkdir(parents=True, exist_ok=True)
    os.chmod(base_dir, 0o755)
    
    # Tạo thư mục herosaga.log nếu chưa có
    current_folder = base_dir / "herosaga.log"
    
    # Xử lý trường hợp herosaga.log đang là file (từ code cũ)
    if current_folder.exists() and current_folder.is_file():
        print(f"WARNING: {current_folder} is a file, converting to directory...")
        # Backup file cũ
        backup_file = base_dir / f"herosaga.log.backup.{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        shutil.move(str(current_folder), str(backup_file))
        print(f"Old log file backed up to: {backup_file}")
    
    current_folder.mkdir(parents=True, exist_ok=True)
    
    # Formatter chi tiết hơn
    formatter = logging.Formatter(
        fmt='%(asctime)s | %(name)s | %(levelname)-8s | %(filename)s:%(lineno)d | %(funcName)s | %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )
    
    # Root logger
    root_logger = logging.getLogger()
    root_logger.setLevel(logging.DEBUG)  # Set DEBUG để capture tất cả
    root_logger.handlers.clear()
    
    # Console handler - chỉ INFO trở lên
    console_handler = logging.StreamHandler()
    console_handler.setLevel(logging.INFO)
    console_handler.setFormatter(formatter)
    root_logger.addHandler(console_handler)
    
    # Danh sách modules cần log - BẮT BUỘC phải match với tên file/module thực tế
    log_modules = [
        'routers.spin',
        'spin',  # Thêm cả tên ngắn
        'routers.leaderboard',
        'leaderboard',
        'routers.shop',
        'shop',
        'routers.bonus_router',
        'bonus_router',
        'routers.dashboard',
        'dashboard',
        'routers.subscriptions_router',
        'subscriptions_router',
        'routers.customer_history_router',
        'customer_history_router',
        'routers.customer_cancellations_router',
        'customer_cancellations_router',
        'routers.gameplay_history',
        'gameplay_history',
        'routers.admin_leaderboard',
        'admin_leaderboard',
        'routers.revenue_reports',
        'revenue_reports',
        'routers.cms_auth_router',
        'cms_auth_router',
        'routers.user_statement',
        'user_statement',
        'routers.system_config',
        'system_config',
        'routers.myid_retry_router',
        'myid_retry_router',
        'routers.myid_retry_queue',
        'myid_retry_queue',
        'tasks.leaderboard_etl',
        'leaderboard_etl',
        '__main__',
        'main',
        'apscheduler',
        'database',
        'myid',
    ]
    
    # Tạo logger riêng cho từng module
    for module_name in log_modules:
        logger = logging.getLogger(module_name)
        logger.setLevel(logging.DEBUG)  # Capture DEBUG level
        logger.propagate = False  # Không propagate lên root
        logger.handlers.clear()  # Clear existing handlers
        
        # Custom handler ghi vào herosaga.log/<module>.log
        file_module_name = module_name.replace('.', '_')
        file_handler = DailyFolderHandler(base_dir, file_module_name)
        file_handler.setLevel(logging.DEBUG)  # Log tất cả DEBUG trở lên
        file_handler.setFormatter(formatter)
        
        logger.addHandler(file_handler)
        logger.addHandler(console_handler)
    
    # Cấu hình specific loggers
    logging.getLogger("uvicorn.access").setLevel(logging.INFO)
    logging.getLogger("uvicorn.error").setLevel(logging.INFO)
    logging.getLogger("fastapi").setLevel(logging.INFO)
    logging.getLogger("sqlalchemy.engine").setLevel(logging.WARNING)
    logging.getLogger("sqlalchemy.pool").setLevel(logging.WARNING)
    
    # Setup scheduler để rotate lúc nửa đêm
    global _scheduler
    _scheduler = BackgroundScheduler()
    _scheduler.add_job(
        rotate_and_compress,
        CronTrigger(hour=0, minute=1),  # 00:01 mỗi ngày
        id='log_rotation',
        name='Daily log folder rotation and compression'
    )
    _scheduler.start()
    
    print(f"✅ Logging configured. Current folder: {current_folder}")
    print(f"✅ Modules configured: {len(log_modules)}")
    print(f"✅ Scheduler started. Next rotation: {_scheduler.get_job('log_rotation').next_run_time}")
    
    # Test log để verify
    for module_name in log_modules[:3]:  # Test 3 modules đầu
        test_logger = logging.getLogger(module_name)
        test_logger.info(f"Logger initialized for {module_name}")
    
    logging.info(f"Logging system initialized with daily folder rotation")
    
    return str(current_folder)


def shutdown_logging():
    """Shutdown scheduler khi app tắt"""
    global _scheduler
    if _scheduler:
        _scheduler.shutdown()
        print("Log rotation scheduler stopped")


def get_module_logger(module_name: str) -> logging.Logger:
    """Helper function để lấy logger cho module cụ thể"""
    return logging.getLogger(module_name)