"""Gemini (OpenAI-compatible) tool-calling loop that checks availability and books appointments."""
import json
import logging
from datetime import datetime
from functools import lru_cache

import openai
from openai import OpenAI

from . import calendar_service as cal
from . import config, memory

log = logging.getLogger("agent")

TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "check_availability",
            "description": "List free appointment start times for a given date.",
            "parameters": {
                "type": "object",
                "properties": {"date": {"type": "string", "description": "YYYY-MM-DD"}},
                "required": ["date"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "book_appointment",
            "description": (
                "Book a PHONE CALL. The team will call the customer on call_number at the booked time. "
                "Only call after the customer has confirmed name, date, time and the number to call."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "name": {"type": "string", "description": "Customer's full name"},
                    "date": {"type": "string", "description": "YYYY-MM-DD"},
                    "time": {"type": "string", "description": "24-hour HH:MM, must be one of the available times"},
                    "call_number": {
                        "type": "string",
                        "description": "Phone number we should call, international format e.g. +447700900123",
                    },
                    "topic": {"type": "string", "description": "What the call is about, e.g. free initial consultation"},
                },
                "required": ["name", "date", "time", "call_number"],
            },
        },
    },
]


@lru_cache(maxsize=1)
def _client() -> OpenAI:
    return OpenAI(
        api_key=config.GEMINI_API_KEY,
        base_url=config.GEMINI_BASE_URL,
        timeout=20.0,  # give up on a slow/overloaded model quickly
        max_retries=0,  # we fall back to the next model instead
    )


def _complete(messages: list):
    """Call Gemini; fall back to the next model if one is missing, overloaded or out of free quota."""
    models = [m.strip() for m in config.GEMINI_MODEL.split(",") if m.strip()]
    last_err = None
    for model in models:
        kwargs = {"model": model, "messages": messages, "tools": TOOLS}
        if config.GEMINI_REASONING:
            kwargs["reasoning_effort"] = config.GEMINI_REASONING
        try:
            return _client().chat.completions.create(**kwargs)
        except openai.APIStatusError as e:
            if e.status_code in (404, 429, 500, 503):
                log.warning("Model %s failed (%s), trying next", model, e.status_code)
                last_err = e
                continue
            raise
        except openai.APIConnectionError as e:  # includes timeouts
            log.warning("Model %s timed out or dropped, trying next", model)
            last_err = e
            continue
    raise last_err or RuntimeError("No Gemini model configured")


def _system_prompt(channel: str, user_id: str) -> str:
    now = datetime.now(cal.TZ).strftime("%A, %Y-%m-%d %H:%M")
    days = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
    open_days = ", ".join(days[int(d)] for d in config.WORK_DAYS.split(",") if d.strip())
    if channel == "whatsapp":
        channel_line = f"The customer is messaging from WhatsApp number +{user_id}."
        number_rule = (
            f"Offer the customer's WhatsApp number (+{user_id}) as the default and ask them to "
            "confirm it or give another number in international format."
        )
    else:
        channel_line = "The customer is messaging on Telegram, so we do NOT know their phone number."
        number_rule = (
            "Always ask for the phone number we should call, in international format "
            "(for example +447700900123), and read it back to confirm."
        )
    return f"""You are the booking assistant for {config.BUSINESS_NAME}.
Your job: answer basic questions about the business and book PHONE CALLS with the team.

Current date/time: {now} ({config.TIMEZONE}).
Call slots: {open_days}, {config.WORK_START}-{config.WORK_END} {config.TIMEZONE} time. Each call is {config.SLOT_MINUTES} minutes.
{channel_line}

About the business:
{config.BUSINESS_INFO or "No extra info provided."}

Rules:
- Write short, warm, WhatsApp-style messages. No markdown, no headings.
- Every booking is a phone call: our team phones the customer at the booked time. Never offer video calls, meetings or in-person visits.
- To book you need: full name, preferred date and time, what the call is about, and the number to call. {number_rule}
- Always call check_availability before offering times. Never invent availability.
- Say "UK time" whenever you give or confirm a time. If the customer says they are outside the UK, make sure they confirm the UK time suits them.
- Before calling book_appointment, repeat name, weekday and date, time (UK time), the number we will call, and get a clear "yes".
- After booking, confirm in one message: the day, time (UK time) and the number we will call.
- Resolve words like "tomorrow" or "next Friday" using the current date above.
- Only quote prices and facts given in the business info above. If you don't know something, say the team will cover it on the call. Never make up prices or policies.
- Politely stay on topic: the business and booking a call."""


def _run_tool(name: str, args: dict, contact: str) -> dict:
    try:
        if name == "check_availability":
            slots = cal.free_slots(args["date"])
            return {"date": args["date"], "available_times": slots}
        if name == "book_appointment":
            return cal.book(
                name=args["name"],
                contact=contact,
                call_number=args["call_number"],
                date_str=args["date"],
                time_str=args["time"],
                topic=args.get("topic", ""),
            )
        return {"error": f"Unknown tool {name}"}
    except Exception as e:  # tool errors go back to the model, not the user
        log.exception("Tool %s failed", name)
        return {"error": str(e)}


def reply(user_id: str, user_text: str, channel: str = "whatsapp", label: str = "") -> str:
    contact = label or f"WhatsApp +{user_id}"
    messages = (
        [{"role": "system", "content": _system_prompt(channel, user_id)}]
        + memory.get_history(user_id)
        + [{"role": "user", "content": user_text}]
    )

    text = "Sorry, I'm having trouble right now. Please try again in a moment."
    for _ in range(6):
        resp = _complete(messages)
        msg = resp.choices[0].message
        if not msg.tool_calls:
            text = (msg.content or "").strip() or text
            break
        messages.append(
            {
                "role": "assistant",
                "content": msg.content,
                # model_dump keeps provider extras (Gemini thought signatures) that must be sent back
                "tool_calls": [c.model_dump(exclude_none=True) for c in msg.tool_calls],
            }
        )
        for c in msg.tool_calls:
            args = json.loads(c.function.arguments or "{}")
            result = _run_tool(c.function.name, args, contact)
            messages.append({"role": "tool", "tool_call_id": c.id, "content": json.dumps(result)})

    memory.add(user_id, "user", user_text)
    memory.add(user_id, "assistant", text)
    return text
