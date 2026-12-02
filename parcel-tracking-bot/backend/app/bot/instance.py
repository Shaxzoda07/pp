"""Bitta Bot va Dispatcher obyekti - admin guruhi, kuryer guruhi va mijoz chatlari uchun umumiy."""
from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode

from ..config import settings

# Token bo'lmasa bot o'chiq turadi (faqat web API ishlaydi)
bot: Bot | None = (
    Bot(token=settings.BOT_TOKEN, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
    if settings.BOT_TOKEN else None
)
dp = Dispatcher()
bot_username: str | None = None
