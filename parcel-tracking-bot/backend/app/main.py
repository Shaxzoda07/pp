"""FastAPI kirish nuqtasi: web API + Telegram bot + scheduler bitta jarayonda."""
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from . import scheduler
from .api import api_router
from .bot import instance
from .bot.runner import start_bot, stop_bot
from .config import settings
from .database import init_db

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")


@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db()
    task = await start_bot()
    scheduler.start()
    yield
    scheduler.stop()
    await stop_bot(task)


app = FastAPI(title="Parcel Tracking Bot API", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.origins,
    allow_origin_regex=settings.WEB_ORIGIN_REGEX or None,
    allow_methods=["GET", "POST", "PATCH", "DELETE"],
    allow_headers=["Content-Type", "X-Client-Token"],
)
app.include_router(api_router)


@app.get("/api/health")
async def health():
    return {"ok": True}


@app.get("/api/config")
async def config():
    """Frontend uchun ochiq sozlamalar (sirlar yo'q)."""
    return {"bot_enabled": instance.bot is not None, "bot_username": instance.bot_username}
