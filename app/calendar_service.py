"""Google Calendar availability + booking using a service account."""
import base64
import json
import threading
from datetime import datetime, time as dtime, timedelta
from functools import lru_cache
from zoneinfo import ZoneInfo

from google.oauth2 import service_account
from googleapiclient.discovery import build

from . import config

TZ = ZoneInfo(config.TIMEZONE)
SCOPES = ["https://www.googleapis.com/auth/calendar"]
_book_lock = threading.Lock()


def _load_info() -> dict:
    raw = config.GOOGLE_SERVICE_ACCOUNT_JSON
    if not raw.lstrip().startswith("{"):
        raw = base64.b64decode(raw).decode()
    return json.loads(raw)


@lru_cache(maxsize=1)
def _service():
    creds = service_account.Credentials.from_service_account_info(_load_info(), scopes=SCOPES)
    return build("calendar", "v3", credentials=creds, cache_discovery=False)


def _hhmm(s: str) -> dtime:
    h, m = s.strip().split(":")
    return dtime(int(h), int(m))


def _work_days() -> set[int]:
    return {int(x) for x in config.WORK_DAYS.split(",") if x.strip()}


def _iso(s: str) -> datetime:
    return datetime.fromisoformat(s.replace("Z", "+00:00"))


def free_slots(date_str: str) -> list[str]:
    """Return free start times ("HH:MM") for a date, within working hours."""
    day = datetime.strptime(date_str, "%Y-%m-%d").date()
    now = datetime.now(TZ)
    if day < now.date() or day > now.date() + timedelta(days=config.MAX_DAYS_AHEAD):
        return []
    if day.weekday() not in _work_days():
        return []

    open_dt = datetime.combine(day, _hhmm(config.WORK_START), tzinfo=TZ)
    close_dt = datetime.combine(day, _hhmm(config.WORK_END), tzinfo=TZ)

    body = {
        "timeMin": open_dt.isoformat(),
        "timeMax": close_dt.isoformat(),
        "timeZone": config.TIMEZONE,
        "items": [{"id": config.GOOGLE_CALENDAR_ID}],
    }
    cal = _service().freebusy().query(body=body).execute()["calendars"][config.GOOGLE_CALENDAR_ID]
    if cal.get("errors"):
        raise RuntimeError(f"Calendar access error: {cal['errors']}")
    busy = [(_iso(b["start"]), _iso(b["end"])) for b in cal.get("busy", [])]

    step = timedelta(minutes=config.SLOT_MINUTES)
    earliest = now + timedelta(hours=config.MIN_NOTICE_HOURS)
    slots, cur = [], open_dt
    while cur + step <= close_dt:
        end = cur + step
        if cur >= earliest and not any(cur < be and end > bs for bs, be in busy):
            slots.append(cur.strftime("%H:%M"))
        cur = end
    return slots


def book(name: str, contact: str, call_number: str, date_str: str, time_str: str, topic: str = "") -> dict:
    """Book a PHONE CALL slot. The team calls `call_number` at the booked time."""
    try:
        time_norm = datetime.strptime(time_str.strip(), "%H:%M").strftime("%H:%M")
    except ValueError:
        return {"ok": False, "error": "Time must be 24-hour HH:MM."}

    with _book_lock:
        slots = free_slots(date_str)
        if time_norm not in slots:
            return {"ok": False, "error": "That time is not available.", "available_times": slots}

        day = datetime.strptime(date_str, "%Y-%m-%d").date()
        start = datetime.combine(day, _hhmm(time_norm), tzinfo=TZ)
        end = start + timedelta(minutes=config.SLOT_MINUTES)
        event = {
            "summary": f"Phone call - {name}",
            "location": f"Phone call to {call_number}",
            "description": (
                "PHONE CALL - booked via WhatsApp AI agent\n"
                f"Call this number: {call_number}\n"
                f"Name: {name}\n"
                f"Contact: {contact}\n"
                f"Topic: {topic or 'n/a'}"
            ),
            "start": {"dateTime": start.isoformat(), "timeZone": config.TIMEZONE},
            "end": {"dateTime": end.isoformat(), "timeZone": config.TIMEZONE},
        }
        created = _service().events().insert(calendarId=config.GOOGLE_CALENDAR_ID, body=event).execute()

    return {
        "ok": True,
        "event_id": created["id"],
        "date": date_str,
        "time": time_norm,
        "duration_minutes": config.SLOT_MINUTES,
        "call_number": call_number,
    }
