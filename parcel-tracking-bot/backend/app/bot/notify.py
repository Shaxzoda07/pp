"""Telegramga yuborish yordamchilari va bildirishnomalarni jo'natuvchi (dispatcher)."""
import asyncio
import html
import logging

from aiogram.exceptions import TelegramBadRequest, TelegramForbiddenError, TelegramRetryAfter
from sqlalchemy import select

from .. import models as m
from ..config import settings
from ..database import SessionLocal
from . import instance

log = logging.getLogger("notify")
_lock = asyncio.Lock()  # bir vaqtda ikki marta yuborishni oldini oladi


async def _send(chat_id: int, text: str, reply_markup=None) -> bool:
    if not instance.bot or not chat_id:
        return False
    try:
        await instance.bot.send_message(chat_id, text, reply_markup=reply_markup)
        return True
    except Exception as exc:  # guruhga yuborib bo'lmasa ilova yiqilmasin
        log.warning("send_message failed (%s): %s", chat_id, exc)
        return False


async def send_admin(text: str, reply_markup=None) -> bool:
    return await _send(settings.ADMIN_GROUP_ID, text, reply_markup)


async def send_courier_group(text: str, reply_markup=None) -> bool:
    return await _send(settings.COURIER_GROUP_ID, text, reply_markup)


async def dispatch_pending() -> int:
    """Telegram ulangan mijozlarga yuborilmagan bildirishnomalarni jo'natadi.
    Event asosida (holat o'zgarganda darhol) ham, scheduler orqali ham chaqiriladi."""
    if not instance.bot:
        return 0
    sent = 0
    async with _lock, SessionLocal() as session:
        rows = (await session.execute(
            select(m.Notification, m.User.telegram_id)
            .join(m.User, m.User.id == m.Notification.user_id)
            .where(m.Notification.sent_telegram.is_(False), m.User.telegram_id.is_not(None))
            .order_by(m.Notification.id).limit(50)
        )).all()
        for notif, tg_id in rows:
            text = f"<b>{html.escape(notif.title)}</b>"
            if notif.body:
                text += f"\n{html.escape(notif.body)}"
            try:
                await instance.bot.send_message(tg_id, text)
                notif.sent_telegram = True
                sent += 1
            except TelegramRetryAfter as exc:
                await asyncio.sleep(min(exc.retry_after, 5))
                break
            except (TelegramForbiddenError, TelegramBadRequest):
                notif.sent_telegram = True  # bot bloklangan - qayta urinmaymiz
            except Exception as exc:
                log.warning("notify failed: %s", exc)
                break  # tarmoq xatosi - keyingi aylanishda qayta uriniladi
        await session.commit()
    return sent
