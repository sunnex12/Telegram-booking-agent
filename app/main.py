import hashlib
import hmac
import json
import logging

from fastapi import BackgroundTasks, FastAPI, HTTPException, Request
from fastapi.responses import PlainTextResponse

from . import agent, config, memory, telegram, whatsapp

logging.basicConfig(level=logging.INFO)
log = logging.getLogger("main")
logging.getLogger("httpx").setLevel(logging.WARNING)  # keep bot tokens out of the logs

app = FastAPI(title="WhatsApp Booking Agent")


@app.on_event("startup")
def startup() -> None:
    memory.init()
    gaps = config.missing()
    if gaps:
        log.warning("Missing environment variables: %s", ", ".join(gaps))


@app.get("/")
def root():
    return {"status": "running"}


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/webhook")
async def verify(request: Request):
    """Meta calls this once when you save the webhook in the dashboard."""
    q = request.query_params
    if q.get("hub.mode") == "subscribe" and q.get("hub.verify_token") == config.VERIFY_TOKEN:
        return PlainTextResponse(q.get("hub.challenge", ""))
    raise HTTPException(status_code=403, detail="Verification failed")


@app.post("/webhook")
async def receive(request: Request, background: BackgroundTasks):
    raw = await request.body()

    if config.APP_SECRET:
        sent = request.headers.get("X-Hub-Signature-256", "")
        expected = "sha256=" + hmac.new(config.APP_SECRET.encode(), raw, hashlib.sha256).hexdigest()
        if not hmac.compare_digest(sent, expected):
            raise HTTPException(status_code=403, detail="Bad signature")

    data = json.loads(raw or "{}")
    for entry in data.get("entry", []):
        for change in entry.get("changes", []):
            value = change.get("value", {})
            for st in value.get("statuses", []):
                # delivery receipts for our replies; failures show the exact reason
                log.info("WhatsApp delivery status: %s %s", st.get("status"), st.get("errors") or "")
            for m in value.get("messages", []):
                background.add_task(handle_message, m)

    # Always 200 fast so Meta doesn't retry
    return {"status": "ok"}


def handle_message(m: dict) -> None:
    msg_id, sender = m.get("id", ""), m.get("from", "")
    if not sender or (msg_id and memory.already_processed(msg_id)):
        return
    try:
        if m.get("type") != "text":
            whatsapp.send_text(sender, "Sorry, I can only read text messages for now. Please type your message.")
            return
        answer = agent.reply(sender, m["text"]["body"], channel="whatsapp")
        whatsapp.send_text(sender, answer)
    except Exception:
        log.exception("Failed handling message from %s", sender)
        try:
            whatsapp.send_text(sender, "Sorry, something went wrong on our side. Please try again shortly.")
        except Exception:
            pass


@app.post("/telegram/{secret}")
async def telegram_webhook(secret: str, request: Request, background: BackgroundTasks):
    if not config.TELEGRAM_BOT_TOKEN or not hmac.compare_digest(secret, config.TELEGRAM_WEBHOOK_SECRET):
        raise HTTPException(status_code=403, detail="Forbidden")
    update = await request.json()
    msg = update.get("message")
    if msg:
        background.add_task(handle_telegram, msg, update.get("update_id"))
    return {"ok": True}


def handle_telegram(msg: dict, update_id) -> None:
    chat_id = msg["chat"]["id"]
    if update_id is not None and memory.already_processed(f"tg-update:{update_id}"):
        return
    try:
        text = (msg.get("text") or "").strip()
        if not text:
            telegram.send_text(chat_id, "Sorry, I can only read text messages. Please type your message.")
            return
        if text.startswith("/start"):
            telegram.send_text(
                chat_id,
                f"Hello! I'm the booking assistant for {config.BUSINESS_NAME}. "
                "I can answer questions and book a phone call with the team. How can I help?",
            )
            return
        telegram.send_typing(chat_id)
        sender = msg.get("from", {})
        handle = f"@{sender['username']}" if sender.get("username") else sender.get("first_name", "unknown")
        label = f"Telegram {handle} (chat {chat_id})"
        answer = agent.reply(f"tg:{chat_id}", text, channel="telegram", label=label)
        telegram.send_text(chat_id, answer)
    except Exception:
        log.exception("Failed handling Telegram message from %s", chat_id)
        try:
            telegram.send_text(chat_id, "Sorry, something went wrong on our side. Please try again shortly.")
        except Exception:
            pass
