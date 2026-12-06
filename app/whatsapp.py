import logging

import httpx

from . import config

log = logging.getLogger("whatsapp")


def send_text(to: str, body: str) -> None:
    url = f"https://graph.facebook.com/{config.GRAPH_VERSION}/{config.PHONE_NUMBER_ID}/messages"
    payload = {
        "messaging_product": "whatsapp",
        "to": to,
        "type": "text",
        "text": {"preview_url": False, "body": body[:4000]},
    }
    headers = {"Authorization": f"Bearer {config.WHATSAPP_TOKEN}"}
    r = httpx.post(url, json=payload, headers=headers, timeout=20)
    if r.status_code >= 400:
        log.error("WhatsApp send failed %s: %s", r.status_code, r.text)
    r.raise_for_status()
