import hashlib
import hmac
import json
import logging

from fastapi import BackgroundTasks, FastAPI, HTTPException, Request
from fastapi.responses import PlainTextResponse

from . import agent, config, memory, whatsapp

logging.basicConfig(level=logging.INFO)
log = logging.getLogger("main")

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
        answer = agent.reply(sender, m["text"]["body"])
        whatsapp.send_text(sender, answer)
    except Exception:
        log.exception("Failed handling message from %s", sender)
        try:
            whatsapp.send_text(sender, "Sorry, something went wrong on our side. Please try again shortly.")
        except Exception:
            pass
