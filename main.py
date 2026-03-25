"""
VoiceIQ — AI Voice Agent
Main FastAPI application entry point
"""

import uvicorn
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import router as api_router
from app.api.websocket import router as ws_router
from app.api.twiml import router as twiml_router
from app.core.config import settings

# ── App factory ──────────────────────────────────────────────────────────────

app = FastAPI(
    title="VoiceIQ — AI Voice Agent",
    description="Real-time AI voice agent powered by FastAPI, WebSocket, Twilio STT/TTS",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Routers ──────────────────────────────────────────────────────────────────

app.include_router(api_router,   prefix="/api",    tags=["API"])
app.include_router(ws_router,    prefix="/ws",     tags=["WebSocket"])
app.include_router(twiml_router, prefix="/twiml",  tags=["TwiML"])

# ── Static files & frontend ───────────────────────────────────────────────────

app.mount("/static", StaticFiles(directory="static"), name="static")

# ── Root → serve UI ──────────────────────────────────────────────────────────

from fastapi.responses import FileResponse

@app.get("/", include_in_schema=False)
async def root():
    return FileResponse("templates/index.html")

@app.get("/admin", include_in_schema=False)
async def admin():
    return FileResponse("templates/admin.html")

@app.get("/history", include_in_schema=False)
async def history():
    return FileResponse("templates/history.html")


# ── Run ──────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=settings.PORT,
        reload=True,
        log_level="info",
    )