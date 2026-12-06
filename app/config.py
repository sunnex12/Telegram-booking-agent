import os

from dotenv import load_dotenv

load_dotenv()


def _get(name: str, default: str = "") -> str:
    return os.environ.get(name, default).strip()


# WhatsApp
WHATSAPP_TOKEN = _get("WHATSAPP_TOKEN")
PHONE_NUMBER_ID = _get("WHATSAPP_PHONE_NUMBER_ID")
VERIFY_TOKEN = _get("VERIFY_TOKEN")
APP_SECRET = _get("META_APP_SECRET")
GRAPH_VERSION = _get("GRAPH_API_VERSION", "v21.0")

# Telegram (free channel)
TELEGRAM_BOT_TOKEN = _get("TELEGRAM_BOT_TOKEN")
TELEGRAM_WEBHOOK_SECRET = _get("TELEGRAM_WEBHOOK_SECRET")  # any long random text, used in the webhook URL

# AI model: Google Gemini through its OpenAI-compatible endpoint (free tier available)
GEMINI_API_KEY = _get("GEMINI_API_KEY")
# Comma-separated; the next one is tried if a model is unavailable or out of free quota
GEMINI_MODEL = _get("GEMINI_MODEL", "gemini-3.7-flash,gemini-3.8-flash,gemini-2.5-flash")
GEMINI_BASE_URL = "https://generativelanguage.googleapis.com/v1beta/openai/"
GEMINI_REASONING = _get("GEMINI_REASONING", "low")  # low = faster replies; empty = model default

# Google Calendar
GOOGLE_SERVICE_ACCOUNT_JSON = _get("GOOGLE_SERVICE_ACCOUNT_JSON")
GOOGLE_CALENDAR_ID = _get("GOOGLE_CALENDAR_ID")

# Business
BUSINESS_NAME = _get("BUSINESS_NAME", "our business")
BUSINESS_INFO = _get("BUSINESS_INFO", "")
TIMEZONE = _get("TIMEZONE", "Africa/Lagos")
WORK_START = _get("WORK_START", "09:00")
WORK_END = _get("WORK_END", "17:00")
WORK_DAYS = _get("WORK_DAYS", "0,1,2,3,4")
SLOT_MINUTES = int(_get("SLOT_MINUTES", "30"))
MIN_NOTICE_HOURS = int(_get("MIN_NOTICE_HOURS", "2"))
MAX_DAYS_AHEAD = int(_get("MAX_DAYS_AHEAD", "60"))

DB_PATH = _get("DB_PATH", "data.db")

_REQUIRED = {
    "GEMINI_API_KEY": GEMINI_API_KEY,
    "GOOGLE_SERVICE_ACCOUNT_JSON": GOOGLE_SERVICE_ACCOUNT_JSON,
    "GOOGLE_CALENDAR_ID": GOOGLE_CALENDAR_ID,
}


def missing() -> list[str]:
    gaps = [k for k, v in _REQUIRED.items() if not v]
    whatsapp_ok = all([WHATSAPP_TOKEN, PHONE_NUMBER_ID, VERIFY_TOKEN])
    telegram_ok = all([TELEGRAM_BOT_TOKEN, TELEGRAM_WEBHOOK_SECRET])
    if not (whatsapp_ok or telegram_ok):
        gaps.append("a channel: set the WhatsApp variables or TELEGRAM_BOT_TOKEN + TELEGRAM_WEBHOOK_SECRET")
    return gaps
