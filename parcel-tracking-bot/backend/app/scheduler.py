"""APScheduler: bildirishnomalarni qayta yuborish, qotib qolgan posilkalar, eski kodlarni tozalash."""
import logging
from datetime import timedelta

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from sqlalchemy import select, update

from . import models as m
from .bot.keyboards import admin_kb
from .bot.notify import dispatch_pending, send_admin
from .bot.render import admin_card
from .config import settings
from .database import SessionLocal

log = logging.getLogger("scheduler")
scheduler = AsyncIOScheduler(timezone="UTC")


async def job_dispatch() -> None:
    """Event bilan yuborilmay qolgan (tarmoq xatosi va h.k.) xabarlarni qayta yuboradi."""
    await dispatch_pending()


async def job_stuck_alert() -> None:
    """STUCK_HOURS soatdan beri o'zgarmagan faol posilkalar haqida adminga bir marta xabar beradi."""
    limit = m.utcnow() - timedelta(hours=settings.STUCK_HOURS)
    async with SessionLocal() as s:
        rows = (await s.execute(select(m.Package).where(
            m.Package.status.in_([m.ACCEPTED, m.PROCESSING, m.IN_TRANSIT, m.PROBLEM]),
            m.Package.updated_at < limit, m.Package.stuck_alerted.is_(False)).limit(20))).scalars().all()
        for p in rows:
            if await send_admin(f"⏰ {settings.STUCK_HOURS} soatdan beri o'zgarmagan:\n\n{admin_card(p)}", admin_kb(p)):
                p.stuck_alerted = True
        await s.commit()


async def job_cleanup() -> None:
    async with SessionLocal() as s:
        await s.execute(update(m.User).where(m.User.link_code_expires < m.utcnow())
                        .values(link_code=None, link_code_expires=None))
        await s.commit()


def start() -> None:
    scheduler.add_job(job_dispatch, "interval", seconds=15, max_instances=1, coalesce=True)
    scheduler.add_job(job_stuck_alert, "interval", minutes=30, max_instances=1, coalesce=True)
    scheduler.add_job(job_cleanup, "interval", minutes=10, max_instances=1, coalesce=True)
    scheduler.start()


def stop() -> None:
    if scheduler.running:
        scheduler.shutdown(wait=False)
