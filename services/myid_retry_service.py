# routers/myid_retry_service.py
import httpx
from logging_config import get_module_logger

logger = get_module_logger(__name__)
WEB_CHARGE_URL = "https://apilocal.metatekvn.com/api/myid/web/charge"

async def call_web_charge_api(msisdn: str, package_name: str) -> dict:
    """Gọi API web charge MyID"""
    try:
        payload = {
            "msisdn": msisdn,
            "cmd": "REGISTER",
            "package_name": package_name,
            "channel": "WEB",
            "sub_service_name": None
        }

        logger.info(f"[MyIDRetry] Calling web charge for {msisdn} - {package_name}")
        async with httpx.AsyncClient(timeout=300) as client:
            response = await client.post(WEB_CHARGE_URL, json=payload)

        if response.status_code == 200:
            result = response.json()
            logger.info(f"[MyIDRetry] Web charge response: {result}")
            return result
        else:
            logger.error(f"[MyIDRetry] Web charge failed: {response.status_code} - {response.text}")
            return {
                "status": "failed",
                "message": f"HTTP {response.status_code}",
                "mps_code": str(response.status_code),
                "mps_message": response.text[:200],
            }

    except Exception as e:
        logger.error(f"[MyIDRetry] Error calling web charge: {e}", exc_info=True)
        return {
            "status": "failed",
            "message": str(e),
            "mps_code": "500",
            "mps_message": str(e)[:200],
        }
