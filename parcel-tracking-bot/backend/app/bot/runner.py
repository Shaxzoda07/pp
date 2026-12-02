"""Botni FastAPI jarayoni ichida ishga tushirish (long polling)."""
import asyncio
import logging

from . import instance

log = logging.getLogger("bot")


async def start_bot() -> asyncio.Task | None:
    if not instance.bot:
        log.warning("BOT_TOKEN yo'q - Telegram bot o'chiq, faqat web API ishlaydi.")
        return None
    from .handlers import admin, courier, customer  # kech import: sirkulyar bog'liqlikdan qochish

    # Tartib muhim: guruh routerlari avval, shaxsiy chat router keyin
    instance.dp.include_routers(admin.router, courier.router, customer.router)
    try:
        me = await instance.bot.get_me()
    except Exception as exc:
        log.error("Bot token yaroqsiz yoki tarmoq xatosi: %s", exc)
        return None
    instance.bot_username = me.username
    await instance.bot.delete_webhook(drop_pending_updates=False)
    log.info("Bot ishga tushdi: @%s", me.username)
    return asyncio.create_task(instance.dp.start_polling(
        instance.bot, handle_signals=False, allowed_updates=instance.dp.resolve_used_update_types()))


async def stop_bot(task: asyncio.Task | None) -> None:
    if task:
        try:
            await instance.dp.stop_polling()
        except RuntimeError:
            pass
        task.cancel()
    if instance.bot:
        await instance.bot.session.close()
