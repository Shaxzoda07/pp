"""Admin va kuryerlarni Telegram ID orqali tekshirish.

Qoida: odam tegishli guruh a'zosi bo'lishi SHART (Telegram serveridan tekshiriladi, soxtalashtirib
bo'lmaydi). Kuryer qo'shimcha ravishda `staff` jadvalida ro'yxatdan o'tgan bo'lishi kerak.
"""
from aiogram import Bot
from aiogram.exceptions import TelegramAPIError
from aiogram.types import User as TgUser
from sqlalchemy import select

from ..config import settings
from ..models import Staff

_OK = {"creator", "administrator", "member"}


async def is_member(bot: Bot, chat_id: int, user_id: int) -> bool:
    if not chat_id:
        return False
    try:
        m = await bot.get_chat_member(chat_id, user_id)
    except TelegramAPIError:
        return False
    return m.status in _OK or (m.status == "restricted" and getattr(m, "is_member", False))


async def upsert_staff(session, tg: TgUser, role: str) -> Staff:
    st = (await session.execute(
        select(Staff).where(Staff.telegram_id == tg.id, Staff.role == role)
    )).scalar_one_or_none()
    if not st:
        st = Staff(telegram_id=tg.id, role=role)
        session.add(st)
    st.full_name, st.username, st.is_active = tg.full_name, tg.username, True
    await session.flush()
    return st


async def ensure_admin(bot: Bot, session, tg: TgUser | None) -> bool:
    """Admin guruhi a'zosi bo'lsa True (va staff jadvaliga yozadi)."""
    if tg is None or not await is_member(bot, settings.ADMIN_GROUP_ID, tg.id):
        return False
    await upsert_staff(session, tg, "admin")
    return True


async def get_courier(bot: Bot, session, tg: TgUser | None) -> Staff | None:
    """Kuryer guruhi a'zosi VA ro'yxatdan o'tgan faol kuryer bo'lsa Staff qaytaradi."""
    if tg is None or not await is_member(bot, settings.COURIER_GROUP_ID, tg.id):
        return None
    return (await session.execute(
        select(Staff).where(Staff.telegram_id == tg.id, Staff.role == "courier", Staff.is_active.is_(True))
    )).scalar_one_or_none()
