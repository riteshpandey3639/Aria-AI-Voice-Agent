# Aria – AI Voice Agent for Aura Skincare

An AI-powered customer support assistant built with Python, FastAPI, Streamlit, SQLite, and the Gemini API.

Aria helps customers with skincare product enquiries, order tracking, return policies, delivery information, and cancellation requests.

## Features

### Customer Support
- English, Hindi, and Hinglish interaction.
- AI-generated customer support responses.
- Voice input through the browser microphone.
- Text-to-speech responses using browser speech synthesis.
- Brand-specific customer support policies.

### Order Management
- Customer verification using order ID and registered phone number's last four digits.
- Order status lookup.
- Cancellation restricted to orders in Processing status.
- Explicit customer confirmation before cancellation.
- Demo order database using all six PDF assessment orders in SQLite.
- Customer Chat → **Sample orders and phone digits** shows the test data and
  restores the original statuses with **Reset demo data**.

### Manager Dashboard
- Configure response language, tone, and length.
- Add custom manager instructions.
- View call history and stored records.
- Review basic call quality scores.

### Backend
- FastAPI REST API.
- SQLite database.
- Gemini API integration with deterministic policy responses.
- WebSocket test endpoints.

## Technology Stack

| Component | Technology |
|---|---|
| Programming language | Python |
| Backend | FastAPI |
| Frontend | Streamlit |
| Database | SQLite |
| AI provider | Google Gemini API |
| Default model | `gemini-3.8-flash` |
| Voice input | streamlit-mic-recorder |
| Voice output | Browser SpeechSynthesis |
| API testing | Swagger UI |

## Project Structure

```text
Aria/
├── backend/
│   ├── main.py
│   ├── database.py
│   ├── aria_engine.py
│   └── twilio_voice.py
├── frontend/
│   ├── assets/
│   │   └── skincare-still-life.jpg
│   └── app.py
├── .streamlit/
│   ├── config.toml
│   └── secrets.toml.example
├── docs/
├── tests/
├── .gitignore
├── requirements.txt
└── README.md
```

The hero photo is a decorative, unbranded skincare still life from
[Unsplash](https://images.unsplash.com/photo-1608571423902-eed4a5ad8108).
It is not a photograph of Aura's actual inventory; replace it with
company-approved product photography for a branded product showcase.

## Installation

### Requirements
- Python 3.10 or later
- A Google Gemini API key for generated responses

### 1. Clone the repository

```bash
git clone YOUR_GITHUB_REPOSITORY_URL
cd Aria
```

### 2. Create a virtual environment

```bash
python -m venv .venv
```

Activate on Windows CMD:

```cmd
.venv\Scripts\activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure the Gemini API

Set the key in the backend process environment (do not put it in Streamlit
Secrets or browser code):

```powershell
$env:GEMINI_API_KEY = "your-gemini-api-key"
# Optional; defaults to gemini-3.8-flash
$env:GEMINI_MODEL = "gemini-3.8-flash"
```

### 5. Start the backend in the same terminal

```bash
python -m uvicorn backend.main:app --reload --port 8000
```

### 6. Start the frontend

Open another terminal:

```bash
streamlit run frontend/app.py
```

Open the Streamlit URL displayed in your terminal.

## Deploying the Streamlit Frontend

The Streamlit Community Cloud app hosts the frontend. The FastAPI backend must
be hosted separately; `127.0.0.1` on Streamlit Cloud points to the Streamlit
app itself, not to your computer.

1. Push this repository to GitHub.
2. In Streamlit Community Cloud, create an app from the repository, select the
   `main` branch, and set the main file to `frontend/app.py`.
3. In the app's **Settings → Secrets**, add the backend's public HTTPS URL:

   ```toml
   ARIA_API_URL = "https://your-api-service.example"
   ```

   For outbound phone calls, also add the same strong API key configured on
   the FastAPI service:

   ```toml
   ARIA_PHONE_API_KEY = "the-same-random-secret-as-the-backend"
   ```

   `.streamlit/secrets.toml.example` shows the expected format. Never commit
   `.streamlit/secrets.toml` or provider credentials.
4. Configure the FastAPI service with `GEMINI_API_KEY` and, optionally,
   `GEMINI_MODEL` (defaults to `gemini-3.8-flash`) in the service's environment
   settings. Never commit the key. If general AI responses fail while policy
   answers still work, check the backend logs for `Aria Gemini Error` and
   verify the key, model access, and API quota.
5. To enable phone calls, configure the backend's Twilio variables
   (`TWILIO_ACCOUNT_SID`, `TWILIO_AUTH_TOKEN`, `TWILIO_PHONE_NUMBER`,
   `PUBLIC_BASE_URL`, `TWILIO_SPEECH_LANGUAGE`) and set
   `ARIA_PHONE_API_KEY` to the same value used in Streamlit Secrets. Twilio
   webhooks require the deployed backend's public HTTPS URL.

The app's `ARIA_API_URL` and `ARIA_PHONE_API_KEY` settings can be supplied as
environment variables locally or through Streamlit Secrets when hosted. The
backend must be publicly reachable by Streamlit. Configure persistent storage for SQLite on the backend host if
call history and order changes must survive service restarts, and set
`ARIA_DATABASE_PATH` to a database file inside that persistent volume (for
example, `/var/data/aria.db`).

## API Documentation

With the backend running, visit:

`http://127.0.0.1:8000/docs`

Important endpoints:

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/health` | Backend health |
| POST | `/chat` | AI customer conversation |
| GET | `/orders/{order_id}` | Verified order lookup |
| POST | `/cancel-order` | Order cancellation |
| POST | `/verify-customer` | Customer verification |
| POST | `/transfer-to-human` | Record escalation |
| GET | `/manager-settings` | Read manager settings |
| POST | `/manager-settings` | Update manager settings |
| POST | `/end-call/{call_id}` | Complete a call record |
| POST | `/telephony/twilio/voice` | Handle an incoming Twilio phone call |
| POST | `/telephony/twilio/turn` | Process each recognized speech turn |
| POST | `/telephony/twilio/status` | Finalize a phone call after it ends |
| POST | `/telephony/twilio/outbound` | Start an authenticated outbound phone call |
| POST | `/telephony/twilio/call/{call_sid}/hangup` | End an authenticated outbound call |

## Phone Call Demo (Twilio)

The phone integration supports inbound calls and user-initiated outbound calls.
In Streamlit, choose **Phone call**, enter a destination in E.164 format, and
select **Start Phone Call**; Aria calls that number. The provider transcribes
each turn, Aria reuses the existing `/chat` logic, and the provider speaks the
reply. Choose **Browser microphone** to keep using the existing browser call
flow. Phone conversations are turn-based, not continuous full-duplex audio.

You need a Twilio account and an outbound-authorized caller ID; an
inbound-capable Twilio number is additionally needed if customers should call
Aria. Number availability, speech recognition, trial-account restrictions,
and caller verification depend on your country and provider account. Your
personal phone is the outbound destination; the app does not use your SIM as
the caller ID.

1. Install the project requirements and configure `GEMINI_API_KEY` for the
   FastAPI process.
2. Expose the FastAPI port using a temporary HTTPS tunnel for testing, or deploy
   the backend behind HTTPS. For a local demo, run `ngrok http 8000` and keep
   it running; copy its HTTPS forwarding URL into `PUBLIC_BASE_URL`. Twilio
   cannot call a localhost URL.
3. In the terminal where you will run FastAPI, set these PowerShell variables:

   ```powershell
   $env:GEMINI_API_KEY = "your-gemini-api-key"
   $env:GEMINI_MODEL = "gemini-3.8-flash"
   $env:TWILIO_ACCOUNT_SID = "AC..."
   $env:TWILIO_AUTH_TOKEN = "your-account-auth-token"
   $env:TWILIO_PHONE_NUMBER = "+14155550100"
   $env:ARIA_PHONE_API_KEY = "a-long-random-secret"
   $env:PUBLIC_BASE_URL = "https://your-public-https-host"
   $env:TWILIO_SPEECH_LANGUAGE = "en-IN"
   ```

   `PUBLIC_BASE_URL` must be the public origin used in your Twilio webhook URL.
   Set the same `ARIA_PHONE_API_KEY` in the FastAPI and Streamlit process
   environments; the Streamlit server uses it to authorize outbound calls.
   Never commit these secrets or put them in browser code. `TWILIO_PHONE_NUMBER`
   must be a Twilio number or caller ID authorized for your account. For Hindi
   manager settings the call uses `hi-IN`; English and Hinglish use `en-IN`.

4. Start the API:

   ```powershell
   python -m uvicorn backend.main:app --host 0.0.0.0 --port 8000
   ```

5. In a separate terminal, configure the Streamlit server's API URL. For a
   single machine use `http://127.0.0.1:8000`; for separate hosted services,
   use the backend's private URL or HTTPS URL:

   ```powershell
   $env:ARIA_API_URL = "http://127.0.0.1:8000"
   $env:ARIA_PHONE_API_KEY = "the-same-long-random-secret"
   streamlit run frontend/app.py
   ```

6. If you also want inbound calls, configure the Twilio phone-number voice
   webhook as `https://your-public-https-host/telephony/twilio/voice` using
   `HTTP POST`, and set the status callback to
   `https://your-public-https-host/telephony/twilio/status` using `HTTP POST`.
7. In Streamlit choose **Phone call**, enter your own verified phone number
   (including country code), and select **Start Phone Call**. Answer the
   outgoing call to speak with Aria. Use **End Call** in Streamlit to hang up.
   The transcript and agent replies are saved in the existing call history
   database. Outbound calls may incur provider charges and are subject to
   account verification and trial restrictions.

The backend validates Twilio's request signature. Keep the public HTTPS URL
stable while calls are in progress and set `PUBLIC_BASE_URL` to that exact
origin. The Gemini API must be reachable by the backend; this phone demo is
not production capacity-tested. Before using it with real
customers, configure legally required AI/transcription notices, obtain any
required consent, and move secrets and the database to production-grade
managed services. For cloud deployment, configure `GEMINI_API_KEY` in the
backend environment and mount persistent storage for SQLite; the local SQLite
file is intended for a single-machine demo.

## Demo Business Policies

- Free delivery on orders of ₹499 or above.
- ₹50 delivery charge below ₹499.
- Estimated delivery: 3–5 business days.
- Returns accepted within 7 days for eligible unopened and unused products in original packaging.
- Damaged products must be reported within 48 hours with photographs.
- Cancellation is allowed only while an order is Processing and after confirmation.
- Cash on Delivery is available up to ₹2,500.
- Medical questions are referred to a qualified doctor.


## Current Limitations

- Browser microphone input is not the same as a real telephone call.
- Browser speech synthesis provides voice output; automatic playback may be restricted by browser permissions.
- The current audio WebSocket is a test endpoint, not a continuous real-time audio pipeline.
- The current human handover endpoint records an escalation but does not notify a live support agent.
- The call quality score is a basic completeness check, not a complete AI quality or policy-compliance evaluation.
- Twilio phone calls are turn-based; continuous audio streaming is not supported.
- The phone integration requires an approved provider account and publicly reachable HTTPS backend.

## Future Improvements

- Continuous real-time audio streaming.
- Additional telephone providers.
- Live human-agent handover.
- Advanced call quality evaluation.
- Secure production database and authentication.
- Scalable deployment for concurrent calls.

## Project Purpose

Aria demonstrates how locally hosted AI, backend APIs, database integration, and browser-based voice interaction can be combined to build an intelligent customer support system.