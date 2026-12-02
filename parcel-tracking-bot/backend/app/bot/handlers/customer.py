"""Mijoz (shaxsiy chat): raqam bo'yicha qidirish, kuzatuv, /my, /link, /lang."""
import secrets

from aiogram import F, Router
from aiogram.filters import Command, CommandObject
from aiogram.types import CallbackQuery, Message
from aiogram.types import User as TgUser
from sqlalchemy import select, update

from ... import models as m
from ...database import SessionLocal
from ...services import packages as svc
from ...texts import bot_text, norm_lang
from ..keyboards import LangCb, SubCb, lang_kb, subscribe_kb
from ..render import customer_text

router = Router(name="customer")
router.message.filter(F.chat.type == "private")
router.callback_query.filter(F.message.chat.type == "private")


async def get_or_create_user(s, tg: TgUser) -> m.User:
    user = (await s.execute(select(m.User).where(m.User.telegram_id == tg.id))).scalar_one_or_none()
    if not user:
        user = m.User(client_token=secrets.token_urlsafe(32), telegram_id=tg.id,
                      language=norm_lang((tg.language_code or "uz")[:2]))
        s.add(user)
        await s.flush()
    return user


async def _is_subscribed(s, user_id: int, pkg_id: int) -> bool:
    return (await s.execute(select(m.Subscription.id).where(
        m.Subscription.user_id == user_id, m.Subscription.package_id == pkg_id))).first() is not None


async def _show_package(msg: Message, number: str) -> None:
    async with SessionLocal() as s:
        user = await get_or_create_user(s, msg.from_user)
        pkg = await svc.get_package(s, number)
        if not pkg:
            await s.commit()
            return await msg.answer(bot_text("not_found", user.language))
        subscribed = await _is_subscribed(s, user.id, pkg.id)
        await s.commit()
    await msg.answer(customer_text(pkg, user.language), reply_markup=subscribe_kb(pkg.id, subscribed, user.language))


@router.message(Command("start"))
async def cmd_start(msg: Message):
    async with SessionLocal() as s:
        user = await get_or_create_user(s, msg.from_user)
        await s.commit()
    await msg.answer(bot_text("welcome", user.language))


@router.message(Command("track"))
async def cmd_track(msg: Message, command: CommandObject):
    num = svc.normalize_number(command.args)
    if not num:
        async with SessionLocal() as s:
            user = await get_or_create_user(s, msg.from_user)
            await s.commit()
        return await msg.answer(bot_text("bad_number", user.language))
    await _show_package(msg, num)


@router.message(Command("my"))
async def cmd_my(msg: Message):
    async with SessionLocal() as s:
        user = await get_or_create_user(s, msg.from_user)
        pkgs = (await s.execute(
            select(m.Package).join(m.Subscription, m.Subscription.package_id == m.Package.id)
            .where(m.Subscription.user_id == user.id).order_by(m.Package.updated_at.desc()).limit(15)
        )).scalars().all()
        await s.commit()
    if not pkgs:
        return await msg.answer(bot_text("no_packages", user.language))
    from ...texts import STATUS_EMOJI, status_label
    lines = [bot_text("my_title", user.language)] + [
        f"{STATUS_EMOJI.get(p.status, '')} <code>{p.tracking_number}</code> - {status_label(p.status, user.language)}"
        for p in pkgs
    ]
    await msg.answer("\n".join(lines))


@router.message(Command("lang"))
async def cmd_lang(msg: Message):
    async with SessionLocal() as s:
        user = await get_or_create_user(s, msg.from_user)
        await s.commit()
    await msg.answer(bot_text("choose_lang", user.language), reply_markup=lang_kb())


@router.callback_query(LangCb.filter())
async def on_lang(cb: CallbackQuery, callback_data: LangCb):
    code = norm_lang(callback_data.code)
    async with SessionLocal() as s:
        user = await get_or_create_user(s, cb.from_user)
        user.language = code
        await s.commit()
    await cb.answer(bot_text("lang_set", code))
    await cb.message.edit_text(bot_text("lang_set", code))


@router.message(Command("link"))
async def cmd_link(msg: Message, command: CommandObject):
    """Web ilovadagi Settings'dan olingan kod bilan Telegram'ni bog'laydi."""
    code = (command.args or "").strip().upper()
    async with SessionLocal() as s:
        me = await get_or_create_user(s, msg.from_user)
        if not code:
            await s.commit()
            return await msg.answer(bot_text("link_usage", me.language))
        web = (await s.execute(select(m.User).where(m.User.link_code == code))).scalar_one_or_none()
        if not web or not web.link_code_expires or web.link_code_expires < m.utcnow():
            await s.commit()
            return await msg.answer(bot_text("link_fail", me.language))
        if web.id != me.id:
            # Bot orqali yaratilgan vaqtincha foydalanuvchi ma'lumotlarini web foydalanuvchiga ko'chiramiz
            have = set((await s.execute(select(m.Subscription.package_id).where(m.Subscription.user_id == web.id))).scalars())
            for sub in (await s.execute(select(m.Subscription).where(m.Subscription.user_id == me.id))).scalars():
                if sub.package_id in have:
                    await s.delete(sub)
                else:
                    sub.user_id = web.id
            await s.execute(update(m.Notification).where(m.Notification.user_id == me.id).values(user_id=web.id))
            await s.execute(update(m.SupportTicket).where(m.SupportTicket.user_id == me.id).values(user_id=web.id))
            await s.flush()
            await s.delete(me)
            await s.flush()
        web.telegram_id = msg.from_user.id
        web.link_code, web.link_code_expires = None, None
        # Eski bildirishnomalar Telegramga yog'ilib ketmasin
        await s.execute(update(m.Notification).where(m.Notification.user_id == web.id).values(sent_telegram=True))
        await s.commit()
    await msg.answer(bot_text("link_ok", web.language))


@router.callback_query(SubCb.filter())
async def on_sub(cb: CallbackQuery, callback_data: SubCb):
    async with SessionLocal() as s:
        user = await get_or_create_user(s, cb.from_user)
        pkg = await svc.get_package_by_id(s, callback_data.pkg, refresh=True)
        if not pkg:
            await s.commit()
            return await cb.answer(bot_text("not_found", user.language), show_alert=True)
        have = await _is_subscribed(s, user.id, pkg.id)
        if callback_data.action == "on" and not have:
            s.add(m.Subscription(user_id=user.id, package_id=pkg.id))
        elif callback_data.action == "off" and have:
            await s.execute(m.Subscription.__table__.delete().where(
                m.Subscription.user_id == user.id, m.Subscription.package_id == pkg.id))
        await s.commit()
    on = callback_data.action == "on"
    await cb.answer(bot_text("subscribed" if on else "unsubscribed", user.language), show_alert=False)
    await cb.message.edit_reply_markup(reply_markup=subscribe_kb(pkg.id, on, user.language))


@router.message(F.text & ~F.text.startswith("/"))
async def on_text(msg: Message):
    """Oddiy matn - posilka raqami deb qabul qilinadi."""
    num = svc.normalize_number(msg.text)
    if not num:
        async with SessionLocal() as s:
            user = await get_or_create_user(s, msg.from_user)
            await s.commit()
        return await msg.answer(bot_text("bad_number", user.language))
    await _show_package(msg, num)
