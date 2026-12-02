"""Kuryerlar guruhi: ro'yxatdan o'tish, qabul/rad etish, yetkazishni boshlash, yetkazildi, joylashuv.

Muhim: faqat posilkaga TAYINLANGAN kuryer tugmalarni ishlata oladi (backend tekshiradi).
"""
from datetime import timedelta

from aiogram import Bot, F, Router
from aiogram.exceptions import TelegramBadRequest
from aiogram.filters import Command
from aiogram.types import CallbackQuery, Message
from sqlalchemy import select

from ... import models as m
from ...config import settings
from ...database import SessionLocal
from ...models import utcnow
from ...services import packages as svc
from ..access import get_courier, is_member, upsert_staff
from ..keyboards import PkgCb, admin_kb, courier_kb
from ..notify import dispatch_pending, send_admin
from ..render import admin_card, courier_card, mention

router = Router(name="courier")
router.message.filter(F.chat.id == settings.COURIER_GROUP_ID)
router.edited_message.filter(F.chat.id == settings.COURIER_GROUP_ID)
router.callback_query.filter(F.message.chat.id == settings.COURIER_GROUP_ID)


@router.message(Command("register", "start"))
async def cmd_register(msg: Message, bot: Bot):
    if msg.from_user is None or not await is_member(bot, settings.COURIER_GROUP_ID, msg.from_user.id):
        return
    async with SessionLocal() as s:
        await upsert_staff(s, msg.from_user, "courier")
        await s.commit()
    await msg.answer(f"✅ {msg.from_user.full_name}, siz kuryer sifatida ro'yxatdan o'tdingiz.")


@router.message(Command("mine"))
async def cmd_mine(msg: Message, bot: Bot):
    async with SessionLocal() as s:
        courier = await get_courier(bot, s, msg.from_user)
        if not courier:
            return await msg.answer("Avval /register yuboring.")
        rows = (await s.execute(select(m.Package).where(
            m.Package.courier_id == courier.id, m.Package.status.in_(m.ACTIVE_STATUSES)))).scalars().all()
    if not rows:
        return await msg.answer("Sizda faol posilka yo'q.")
    for p in rows:
        await msg.answer(courier_card(p), reply_markup=courier_kb(p))


@router.callback_query(PkgCb.filter())
async def on_action(cb: CallbackQuery, callback_data: PkgCb, bot: Bot):
    act = callback_data.action
    admin_note: str | None = None
    async with SessionLocal() as s:
        courier = await get_courier(bot, s, cb.from_user)
        if not courier:
            return await cb.answer("Avval /register yuboring", show_alert=True)
        pkg = await svc.get_package_by_id(s, callback_data.pkg, lock=True, refresh=True)
        # Callback backend tomonida tekshiriladi: faqat tayinlangan kuryer
        if not pkg or pkg.courier_id != courier.id:
            return await cb.answer("Bu posilka sizga biriktirilmagan", show_alert=True)
        if pkg.status in (m.DELIVERED, m.CANCELLED):
            return await cb.answer("Posilka yakunlangan", show_alert=True)

        who = mention(courier)
        if act == "acc":
            if pkg.assignment_state != "pending":
                return await cb.answer("Allaqachon qabul qilingan", show_alert=True)
            try:
                pkg.assignment_state = "accepted"
                await svc.change_status(s, pkg, m.HANDED_TO_COURIER, actor_role="courier", actor_tg_id=cb.from_user.id)
            except svc.TransitionError:
                await s.rollback()
                return await cb.answer("Hozir qabul qilib bo'lmaydi", show_alert=True)
            admin_note = f"✅ {who} qabul qildi: <code>{pkg.tracking_number}</code>"

        elif act == "rej":
            if pkg.assignment_state != "pending":
                return await cb.answer("Rad etib bo'lmaydi", show_alert=True)
            pkg.courier_id, pkg.assignment_state = None, "none"
            svc.add_log(s, pkg, f"courier_rejected:{courier.id}", actor_role="courier", actor_tg_id=cb.from_user.id)
            await s.commit()
            await cb.answer("Rad etildi")
            try:
                await cb.message.edit_text(f"🚫 <code>{pkg.tracking_number}</code> - rad etildi.")
            except TelegramBadRequest:
                pass
            pkg = await svc.get_package_by_id(s, pkg.id, refresh=True)
            # Adminlarga qayta tayinlash tugmasi bilan xabar
            await send_admin(f"🚫 {who} rad etdi.\n\n{admin_card(pkg)}", admin_kb(pkg))
            return

        elif act == "go":
            if pkg.assignment_state != "accepted" or pkg.status != m.HANDED_TO_COURIER or pkg.delivery_started:
                return await cb.answer("Hozir bu amalni bajarib bo'lmaydi", show_alert=True)
            pkg.delivery_started = True
            await svc.add_info_event(s, pkg, "delivery_started", actor_role="courier", actor_tg_id=cb.from_user.id)
            admin_note = f"🚀 {who} yetkazishni boshladi: <code>{pkg.tracking_number}</code>"

        elif act == "done":
            if not pkg.delivery_started or pkg.status != m.HANDED_TO_COURIER:
                return await cb.answer("Avval yetkazishni boshlang", show_alert=True)
            try:
                await svc.change_status(s, pkg, m.DELIVERED, actor_role="courier", actor_tg_id=cb.from_user.id)
            except svc.TransitionError:
                return await cb.answer("Hozir bajarib bo'lmaydi", show_alert=True)
            admin_note = f"📬 {who} yetkazdi: <code>{pkg.tracking_number}</code>"
        else:
            return await cb.answer("Noma'lum amal", show_alert=True)

        await s.commit()
        pkg = await svc.get_package_by_id(s, pkg.id, refresh=True)

    await cb.answer("Bajarildi")
    try:
        await cb.message.edit_text(courier_card(pkg), reply_markup=courier_kb(pkg))
    except TelegramBadRequest:
        pass
    if admin_note:
        await send_admin(admin_note)
    await dispatch_pending()


async def _save_location(msg: Message, bot: Bot) -> None:
    """Kuryer joylashuvi (oddiy yoki Live Location) -> kuryerning faol yetkazishlariga yoziladi."""
    if not msg.location:
        return
    async with SessionLocal() as s:
        courier = await get_courier(bot, s, msg.from_user)
        if not courier:
            return
        rows = (await s.execute(select(m.Package).where(
            m.Package.courier_id == courier.id, m.Package.status == m.HANDED_TO_COURIER,
            m.Package.delivery_started.is_(True)).with_for_update())).scalars().all()
        now = utcnow()
        for p in rows:
            p.last_lat, p.last_lng = msg.location.latitude, msg.location.longitude
            # Live Location tez-tez yangilanadi: tarixga daqiqada bir marta yozamiz
            if not p.last_location_at or now - p.last_location_at >= timedelta(seconds=60):
                p.last_location_at = now
                s.add(m.PackageEvent(package_id=p.id, kind="location", status=p.status, actor_role="courier",
                                     actor_tg_id=msg.from_user.id, lat=msg.location.latitude, lng=msg.location.longitude))
        await s.commit()


@router.message(F.location)
async def on_location(msg: Message, bot: Bot):
    await _save_location(msg, bot)


@router.edited_message(F.location)
async def on_live_location(msg: Message, bot: Bot):
    await _save_location(msg, bot)
