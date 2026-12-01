import logging
import requests
from config import settings

logger = logging.getLogger(__name__)


class SMSService:
    """Service to send OTP and transactional SMS to mobile numbers."""

    def send_otp(self, mobile: str, otp: str) -> bool:
        """
        Sends an OTP to the given mobile number via Fast2SMS if verified/funded.
        Returns True only if the SMS gateway explicitly confirms acceptance.
        """
        message = f"Your RouteRadar verification OTP is: {otp}. Valid for 5 minutes."

        if getattr(settings, "fast2sms_api_key", None):
            try:
                digits = "".join(ch for ch in (mobile or "") if ch.isdigit())
                cleaned_mobile = digits[-10:] if len(digits) >= 10 else mobile.strip()
                url = "https://www.fast2sms.com/dev/bulkV2"
                headers = {"authorization": settings.fast2sms_api_key}
                payload = {
                    "variables_values": otp,
                    "route": "otp",
                    "numbers": cleaned_mobile,
                }
                response = requests.post(
                    url,
                    data=payload,
                    headers=headers,
                    timeout=5,
                )
                if response.status_code == 200:
                    try:
                        body = response.json()
                    except Exception:
                        body = {}
                    if body.get("return") is True:
                        logger.info("Fast2SMS OTP sent successfully to %s", cleaned_mobile)
                        return True
                logger.warning(
                    "Fast2SMS rejected SMS (status %s): %s",
                    response.status_code,
                    response.text,
                )
                return False
            except Exception as e:
                logger.error("Error sending SMS via Fast2SMS: %s", e)
                return False

        logger.info("SMS gateway disabled/unconfigured; fallback log for %s: %s", mobile, message)
        return False


sms_service = SMSService()
