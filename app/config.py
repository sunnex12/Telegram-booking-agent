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

# OpenAI
OPENAI_API_KEY = _get("OPENAI_API_KEY")
OPENAI_MODEL = _get("OPENAI_MODEL", "gpt-5-mini")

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
    "WHATSAPP_TOKEN": WHATSAPP_TOKEN,
    "WHATSAPP_PHONE_NUMBER_ID": PHONE_NUMBER_ID,
    "VERIFY_TOKEN": VERIFY_TOKEN,
    "OPENAI_API_KEY": OPENAI_API_KEY,
    "GOOGLE_SERVICE_ACCOUNT_JSON": GOOGLE_SERVICE_ACCOUNT_JSON,
    "GOOGLE_CALENDAR_ID": GOOGLE_CALENDAR_ID,
}


def missing() -> list[str]:
    return [k for k, v in _REQUIRED.items() if not v]
