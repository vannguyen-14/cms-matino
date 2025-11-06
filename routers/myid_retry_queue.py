# routers/myid_retry_queue.py
import asyncio
from logging_config import get_module_logger
from datetime import datetime, timezone, timedelta
from database import get_db
from models.myid_models import MyIDCustomerHistory
from models.myid_retry_queue_list_model import MyIDRetryQueueList
from models.myid_retry_model import MyIDRetrySuccess, MyIDRetryFailed
from services.myid_retry_service import call_web_charge_api

logger = get_module_logger(__name__)

MYANMAR_TZ = timezone(timedelta(hours=6, minutes=30))
retry_queue = asyncio.Queue()
MAX_CONCURRENT = 5  # Giới hạn số lượng request chạy song song


async def worker(db_factory):
    while True:
        item = await retry_queue.get()
        msisdn = item["msisdn"]
        package_name = item["package_name"]
        queue_id = item["id"]
        retry_by = item["retry_by"]
        now = datetime.now(MYANMAR_TZ)

        try:
            async for db in db_factory():
                result = await call_web_charge_api(msisdn, package_name)

                if result.get("status") == "success":
                    db.add(MyIDRetrySuccess(
                        msisdn=msisdn,
                        package_name=package_name,
                        original_transaction_id=item.get("original_transaction_id"),
                        retry_transaction_id=result.get("transaction_id"),
                        retry_datetime=now,
                        retry_by=retry_by,
                        mps_code=result.get("mps_code"),
                        mps_message=result.get("mps_message"),
                        note="Queue retry success"
                    ))
                    # Xóa record khỏi queue list
                    await db.execute(
                        MyIDRetryQueueList.__table__.delete().where(MyIDRetryQueueList.id == queue_id)
                    )
                    await db.commit()
                    logger.info(f"✅ {msisdn} success, removed from retry_queue_list")

                else:
                    db.add(MyIDRetryFailed(
                        msisdn=msisdn,
                        package_name=package_name,
                        original_transaction_id=item.get("original_transaction_id"),
                        retry_transaction_id=result.get("transaction_id"),
                        retry_datetime=now,
                        retry_by=retry_by,
                        mps_code=result.get("mps_code"),
                        mps_message=result.get("mps_message"),
                        last_error=result.get("message"),
                        note="Queue retry failed"
                    ))
                    await db.execute(
                        MyIDRetryQueueList.__table__.delete().where(MyIDRetryQueueList.id == queue_id)
                    )
                    await db.commit()
                    logger.warning(f"❌ {msisdn} failed, removed from retry_queue_list")

        except Exception as e:
            logger.error(f"💥 Error processing {msisdn}: {e}", exc_info=True)
        finally:
            retry_queue.task_done()
