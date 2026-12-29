from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.database import db
from app.routers import (
    agents,
    agreements,
    auth,
    conversation,
    emergency,
    intelligence,
    investigations,
    lending,
    merchants,
    simulator,
    transactions,
    voice,
    wallets,
)
from app.services.seed_service import seed_database
from app.services.ws_manager import ws_manager


@asynccontextmanager
async def lifespan(app: FastAPI):
    seed_database(force=False)
    yield


app = FastAPI(
    title=settings.app_name,
    version=settings.version,
    description=settings.simulation_banner,
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(wallets.router)
app.include_router(transactions.router)
app.include_router(merchants.router)
app.include_router(lending.router)
app.include_router(intelligence.router)
app.include_router(investigations.router)
app.include_router(agents.router)
app.include_router(simulator.router)
app.include_router(conversation.router)
app.include_router(voice.router)
app.include_router(agreements.router)
app.include_router(emergency.router)


@app.get("/")
def root():
    return {
        "service": settings.app_name,
        "version": settings.version,
        "db_mode": db.mode,
        "simulation_notice": settings.simulation_banner,
        "docs": "/docs",
    }


@app.get("/health")
def health():
    return {"status": "ok", "db_mode": db.mode, "collections": db.collection_stats()}


@app.websocket("/ws/events")
async def websocket_events(websocket: WebSocket):
    await ws_manager.connect(websocket)
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        ws_manager.disconnect(websocket)
    except Exception:
        ws_manager.disconnect(websocket)
