# 🎙️ VoiceIQ — AI Voice Agent

A production-grade AI Voice Agent built with **FastAPI**, **WebSockets**, **real-time streaming**, and **Twilio** telephony. Upload any knowledge document, call a user, and the agent answers their spoken questions live — all streamed to the browser in real time.

---

## 🏗️ Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                        BROWSER (UI)                             │
│  ┌──────────────┐   WebSocket (real-time)   ┌───────────────┐  │
│  │  Upload Doc  │◄─────────────────────────►│  Live Q&A Log │  │
│  │  Start Call  │                           │  Term Stream  │  │
│  └──────┬───────┘                           └───────────────┘  │
└─────────┼───────────────────────────────────────────────────────┘
          │ REST                              ▲ WS events
          ▼                                  │
┌─────────────────────────────────────────────────────────────────┐
│                     FastAPI Backend                             │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌───────────────┐  │
│  │ /api/*   │  │ /ws/*    │  │ /twiml/* │  │ SessionStore  │  │
│  │ routes   │  │ websocket│  │ webhooks │  │ ConnectionMgr │  │
│  └──────────┘  └──────────┘  └──────────┘  └───────────────┘  │
│  ┌──────────────────┐  ┌────────────────┐  ┌────────────────┐  │
│  │ DocumentService  │  │ TwilioService  │  │StreamingService│  │
│  │ (parse + search) │  │ (calls+TwiML)  │  │  (WS events)  │  │
│  └──────────────────┘  └────────────────┘  └────────────────┘  │
└─────────────────────────────┬───────────────────────────────────┘
                              │ webhook (ngrok tunnel)
                              ▼
┌─────────────────────────────────────────────────────────────────┐
│                         TWILIO                                  │
│  1. Dials user phone                                            │
│  2. TTS: Greet via Amazon Polly (FREE)                         │
│  3. STT: <Gather input="speech"> captures question (FREE)       │
│  4. POST /twiml/answer with SpeechResult                        │
│  5. TTS: Read document answer back to user                      │
└─────────────────────────────────────────────────────────────────┘
```

---

## 📁 Project Structure

```
voiceiq/
├── main.py                          # FastAPI app factory + entry point
├── requirements.txt
├── .env.example                     # Copy to .env and fill in
├── .gitignore
│
├── app/
│   ├── __init__.py
│   │
│   ├── api/
│   │   ├── __init__.py
│   │   ├── routes.py                # REST: upload, call, status, QA log
│   │   ├── websocket.py             # WS: real-time browser streaming
│   │   └── twiml.py                 # Twilio webhooks: greet, answer, status
│   │
│   ├── core/
│   │   ├── __init__.py
│   │   ├── config.py                # Pydantic settings from .env
│   │   ├── connection_manager.py    # WebSocket connection registry
│   │   └── session_store.py         # In-memory session + document store
│   │
│   ├── models/
│   │   ├── __init__.py
│   │   └── schemas.py               # Pydantic request/response schemas
│   │
│   └── services/
│       ├── __init__.py
│       ├── document_service.py      # File parsing + keyword Q&A search
│       ├── twilio_service.py        # Call init + TwiML builders
│       └── streaming_service.py     # WebSocket event emitters
│
├── static/
│   ├── css/main.css                 # Terminal/cyberpunk UI styles
│   └── js/app.js                    # WS client + REST calls + streaming UI
│
└── templates/
    └── index.html                   # Main UI template
```

---

## 🛠️ Tech Stack — All Free

| Component | Tool | Cost |
|-----------|------|------|
| Web framework | FastAPI | Free / OSS |
| Real-time streaming | WebSocket (built-in) | Free |
| Telephony | Twilio (free trial) | $15.50 credit |
| STT (Speech-to-Text) | Twilio `<Gather input="speech">` | Included |
| TTS (Text-to-Speech) | Amazon Polly via Twilio `<Say>` | Included |
| Document parsing | pdfplumber + python-docx | Free / OSS |
| Tunnel (local dev) | ngrok free tier | Free |
| ASGI server | Uvicorn | Free / OSS |

---

## 🚀 Quick Start

### 1. Clone & install

```bash
git clone <repo-url>
cd voiceiq
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

### 2. Configure environment

```bash
cp .env.example .env
```

Edit `.env`:

```env
TWILIO_ACCOUNT_SID=ACxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
TWILIO_AUTH_TOKEN=your_auth_token_here
TWILIO_PHONE_NUMBER=+14155551234
BASE_URL=https://xxxx.ngrok.io     # fill after step 4
PORT=8000
```

Get Twilio credentials: [console.twilio.com](https://console.twilio.com)

### 3. Create uploads directory

```bash
mkdir uploads
```

### 4. Start ngrok tunnel

```bash
# In a separate terminal
ngrok http 8000
# Copy the https://xxxx.ngrok.io URL → paste as BASE_URL in .env
```

### 5. Start the server

```bash
uvicorn main:app --reload --port 8000
```

### 6. Use the app

1. Open **http://localhost:8000**
2. Upload a document (PDF, DOCX, TXT, MD, or CSV)
3. Enter the phone number to call (must be verified on Twilio trial)
4. Click **CALL USER NOW**
5. Answer your phone — ask questions, hear answers in real time
6. Watch the live Q&A feed and system log in the browser

---

## 📞 Call Flow (Step by Step)

```
Browser                FastAPI              Twilio              User Phone
  │                       │                    │                     │
  │── POST /api/upload ──►│                    │                     │
  │◄── doc_id ────────────│                    │                     │
  │                       │                    │                     │
  │── POST /api/call ────►│── calls.create ───►│                     │
  │◄── call_sid ──────────│                    │── DIAL ────────────►│
  │                       │                    │                     │
  │◄── WS: call_status ───│◄─ status=ringing ──│                     │
  │                       │                    │◄── ANSWER ──────────│
  │                       │◄─ GET /twiml/greet─│                     │
  │                       │── TwiML (TTS) ────►│── "Hello! Ask me…"─►│
  │◄── WS: in-progress ───│                    │                     │
  │                       │                    │◄── spoken question ─│
  │                       │◄─ POST /twiml/answer (SpeechResult) ─────│
  │◄── WS: stt_result ────│                    │                     │
  │◄── WS: thinking ──────│                    │                     │
  │                       │── search doc ──────│                     │
  │◄── WS: answer_stream──│                    │                     │  (word by word)
  │                       │── TwiML (TTS) ────►│── read answer ─────►│
  │                       │                    │                     │
  │                       │                    │   [loop for more Qs] │
```

---

## 🌐 API Reference

### REST Endpoints

| Method | Path | Description |
|--------|------|-------------|
| `POST` | `/api/upload` | Upload & index a document |
| `GET`  | `/api/docs` | List all documents |
| `POST` | `/api/call` | Initiate a Twilio call |
| `GET`  | `/api/session/{id}/status` | Get call session status |
| `GET`  | `/api/session/{id}/qa` | Get Q&A log for session |
| `GET`  | `/api/health` | Health check |

### WebSocket

```
ws://localhost:8000/ws/session/{session_id}
```

**Events received from server:**

| Event | Payload | Description |
|-------|---------|-------------|
| `connected` | `{session_id, message}` | Connection ack |
| `call_status` | `{status, call_sid}` | Call lifecycle update |
| `stt_result` | `{transcript}` | User's spoken question |
| `agent_thinking` | `{thinking: true}` | Doc search started |
| `answer_stream` | `{partial, done, confidence}` | Streaming answer |
| `error` | `{message}` | Error notification |

**Events sent to server:**

| Event | Description |
|-------|-------------|
| `ping` | Keep-alive |
| `get_status` | Request current status |

### TwiML Webhooks (called by Twilio)

| Path | Description |
|------|-------------|
| `GET/POST /twiml/greet` | Greeting + open STT gather |
| `POST /twiml/answer` | Receive speech → search → TTS reply |
| `POST /twiml/status` | Call lifecycle status callback |

---

## ⚠️ Twilio Free Trial Notes

- You can only call **verified numbers** on trial
- Go to: Twilio Console → Phone Numbers → Verified Caller IDs
- Trial adds a brief disclaimer before connecting the call
- $15.50 free credit ≈ ~30 minutes of calls

---

## 🔧 Troubleshooting

| Problem | Fix |
|---------|-----|
| "Not a verified number" | Verify number in Twilio console |
| Webhook not reached | Ensure ngrok is running and `BASE_URL` matches |
| Document parse error | Check file is valid and under 10 MB |
| WebSocket disconnects | Normal — auto-reconnects every 3 seconds |
| No speech detected | Speak clearly after the beep; check `STT_LANGUAGE` setting |
