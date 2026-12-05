# WhatsApp AI Booking Agent

Customers message the client's WhatsApp number. The AI agent answers questions, checks the client's Google Calendar, and books **phone calls**. The customer confirms the number to call, and the event (with that number in the title location and description) lands on the calendar.

Flow: WhatsApp Cloud API -> `/webhook` (FastAPI) -> OpenAI tool-calling -> Google Calendar -> reply on WhatsApp.

## What you need (accounts and keys)

| Need | Where |
|---|---|
| Meta Developer app + WhatsApp product | developers.facebook.com |
| Meta Business Portfolio owned by the client (add yourself as admin) | business.facebook.com |
| A phone number for the bot (not active on regular WhatsApp) | Client's SIM or a new one |
| Permanent WhatsApp token (System User) | Business Settings > System users |
| OpenAI API key | platform.openai.com |
| Google Cloud project + service account JSON | console.cloud.google.com |
| Client's Google Calendar ID | Calendar settings > Integrate calendar |
| GitHub repo + a host (Render/Railway/Fly) | |

## 1. Google Calendar setup
1. Google Cloud Console: new project, enable **Google Calendar API**.
2. IAM & Admin > Service Accounts > create one > Keys > Add key > JSON. Download it.
3. Open the client's Google Calendar > Settings > **Share with specific people** > add the service account's email (`...@...iam.gserviceaccount.com`) with **Make changes to events**.
4. Copy the **Calendar ID** from Settings > Integrate calendar.
5. Put the JSON in `GOOGLE_SERVICE_ACCOUNT_JSON` (one line, or base64: `base64 -w0 key.json`).

## 2. Run locally
```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env     # fill in values
uvicorn app.main:app --reload --port 8000
ngrok http 8000          # gives you a temporary HTTPS URL for testing
```

## 3. Push to GitHub
```bash
git init && git add . && git commit -m "WhatsApp booking agent"
git branch -M main
git remote add origin https://github.com/<your-username>/whatsapp-booking-agent.git
git push -u origin main
```
`.env` and key files are git-ignored. Never commit secrets.

## 4. Deploy (GitHub -> host)
Render: New > Web Service > connect the GitHub repo (it reads `render.yaml`). Add the environment variables from `.env.example` in the dashboard. Every `git push` redeploys.
Use a paid instance for production: free tiers sleep and delay webhook replies, and the SQLite file resets on redeploy (add a persistent disk or move history to Postgres for long-term memory).

Your webhook URL is `https://<your-service>.onrender.com/webhook`.

## 5. Connect WhatsApp
1. Meta app > WhatsApp > **Configuration** > Webhook: Callback URL = your `/webhook` URL, Verify token = your `VERIFY_TOKEN` > Verify and save.
2. Under Webhook fields, **subscribe to `messages`**. (Skipping this = no messages arrive.)
3. Meta app > Settings > Basic > copy **App Secret** into `META_APP_SECRET`.
4. WhatsApp > API Setup: copy **Phone number ID** into `WHATSAPP_PHONE_NUMBER_ID`.

### Test first (Meta test number)
API Setup gives a free test number and a 24-hour temporary token. Add your own phone as a recipient, put the temporary token in `WHATSAPP_TOKEN`, and message the test number.

### Go live on the client's number
1. Client creates (or you create with her) a Meta Business Portfolio; she adds you as admin.
2. WhatsApp Manager > Phone numbers > **Add phone number**. Verify by SMS/call. The number must not be active on the normal WhatsApp app (delete that account first), unless using Meta's coexistence option for WhatsApp Business app numbers, so check current eligibility.
3. Get the display name approved. Add a payment method to the WhatsApp account.
4. Business Settings > Users > System users > create > assign the app and WhatsApp account > generate token with `whatsapp_business_management` and `whatsapp_business_messaging`. Use it as `WHATSAPP_TOKEN` (permanent).
5. Replace `WHATSAPP_PHONE_NUMBER_ID` with the client's number ID, redeploy, and message the number.
6. Complete **Business Verification** to raise messaging limits.

Customer-initiated chats can be answered freely for 24 hours. Messages you start (e.g. appointment reminders) need an approved template.

## iClimb Executives settings
Copy the values from `iclimb.env.example` into the host's environment variables.

## Customize
- Business facts the bot may answer: `BUSINESS_INFO`
- Hours, slot length, days: `WORK_START`, `WORK_END`, `WORK_DAYS`, `SLOT_MINUTES`
- Tone and rules: `_system_prompt()` in `app/agent.py`
- New abilities (cancel/reschedule): add a function in `app/calendar_service.py`, a schema in `TOOLS` and a branch in `_run_tool` in `app/agent.py`

## Notes
- Service accounts cannot email invites to customers; the customer's name and number go in the event description.
- Webhook signatures are verified when `META_APP_SECRET` is set.
