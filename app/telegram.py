import logging

import httpx

from . import config

log = logging.getLogger("telegram")


def _url(method: str) -> str:
    return f"https://api.telegram.org/bot{config.TELEGRAM_BOT_TOKEN}/{method}"


def send_text(chat_id: int | str, body: str) -> None:
    r = httpx.post(_url("sendMessage"), json={"chat_id": chat_id, "text": body[:4000]}, timeout=20)
    if r.status_code >= 400:
        log.error("Telegram send failed %s: %s", r.status_code, r.text)
    r.raise_for_status()


def send_typing(chat_id: int | str) -> None:
    try:
        httpx.post(_url("sendChatAction"), json={"chat_id": chat_id, "action": "typing"}, timeout=10)
    except Exception:
        pass
