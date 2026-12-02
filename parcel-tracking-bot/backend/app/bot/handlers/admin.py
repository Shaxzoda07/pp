"""Admin guruhi: posilka yaratish, holat o'zgartirish, kuryer tayinlash va qayta tayinlash.

Har bir amal oldin Telegram ID orqali tekshiriladi (admin guruhi a'zosimi?), keyin
ma'lumotlar bazasidagi joriy holat bo'yicha validatsiya qilinadi.
"""
from aiogram import Bot, F, Router
from aiogram.exceptions import TelegramBadRequest
from aiogram.filters import Command, CommandObject
from aiogram.types import CallbackQuery, Message
from pydantic import ValidationError
from sqlalchemy import select

from ... import models as m
from ...config import settings
from ...database import SessionLocal
from ...schemas import PackageCreate
from ...services import packages as svc
from ..access import ensure_admin, is_member
from ..keyboards import PkgCb, admin_kb, confirm_cancel_kb, courier_kb, couriers_kb
from ..notify import dispatch_pending, send_courier_group
from ..render import admin_card, courier_card, mention

router = Router(name="admin")
router.message.filter(F.chat.id == settings.ADMIN_GROUP_ID)
router.callback_query.filter(F.message.chat.id == settings.ADMIN_GROUP_ID)

STATUS_CODES = {"pr": m.PROCESSING, "tr": m.IN_TRANSIT, "pb": m.PROBLEM}

HELP = (
    "<b>Admin buyruqlari</b>\n"
    "/new Ism | Telefon | Qayerdan | Qayerga | Izoh(ixtiyoriy) - yangi posilka\n"
    "/find RAQAM - posilkani topish\n"
    "/list - oxirgi faol posilkalar\n"
    "/couriers - kuryerlar ro'yxati\n\n"
    "Kuryerlar kuryer guruhida /register yuborishi kerak."
)


async def _show(cb: CallbackQuery, pkg: m.Package, text: str | None = None, kb="auto") -> None:
    """Admin kartochkasini joyida yangilaydi."""
    try:
        await cb.message.edit_text(text or admin_card(pkg), reply_markup=admin_kb(pkg) if kb == "auto" else kb)
    except TelegramBadRequest:
        pass  # "message is not modified"


@router.message(Command("help", "start"))
async def cmd_help(msg: Message):
    await msg.answer(HELP)


@router.message(Command("new"))
async def cmd_new(msg: Message, command: CommandObject, bot: Bot):
    async with SessionLocal() as s:
        if not await ensure_admin(bot, s, msg.from_user):
            return
        parts = [p.strip() for p in (command.args or "").split("|")]
        if len(parts) < 4:
            return await msg.answer("Format: <code>/new Ism | Telefon | Qayerdan | Qayerga | Izoh</code>")
        try:
            data = PackageCreate(recipient_name=parts[0], recipient_phone=parts[1], origin=parts[2],
                                 destination=parts[3], description=parts[4] if len(parts) > 4 else "")
        except ValidationError:
            return await msg.answer("❌ Ma'lumotlar noto'g'ri (ism, telefon yoki manzil). /help ni ko'ring.")
        pkg = await svc.create_package(s, **data.model_dump(), created_by_tg=msg.from_user.id)
        await s.commit()
    await msg.answer(admin_card(pkg), reply_markup=admin_kb(pkg))


@router.message(Command("find"))
async def cmd_find(msg: Message, command: CommandObject, bot: Bot):
    async with SessionLocal() as s:
        if not await ensure_admin(bot, s, msg.from_user):
            return
        num = svc.normalize_number(command.args)
        pkg = await svc.get_package(s, num) if num else None
    if not pkg:
        return await msg.answer("Posilka topilmadi.")
    await msg.answer(admin_card(pkg), reply_markup=admin_kb(pkg))


@router.message(Command("list"))
async def cmd_list(msg: Message, bot: Bot):
    async with SessionLocal() as s:
        if not await ensure_admin(bot, s, msg.from_user):
            return
        rows = (await s.execute(select(m.Package).where(m.Package.status.in_(m.ACTIVE_STATUSES))
                                .order_by(m.Package.updated_at.desc()).limit(10))).scalars().all()
    if not rows:
        return await msg.answer("Faol posilkalar yo'q.")
    from ...texts import status_label
    await msg.answer("\n".join(f"<code>{p.tracking_number}</code> - {status_label(p.status, 'uz')}" for p in rows))


@router.message(Command("couriers"))
async def cmd_couriers(msg: Message, bot: Bot):
    async with SessionLocal() as s:
        if not await ensure_admin(bot, s, msg.from_user):
            return
        rows = (await s.execute(select(m.Staff).where(m.Staff.role == "courier", m.Staff.is_active.is_(True)))).scalars().all()
    await msg.answer("\n".join(f"🧑‍✈️ {mention(c)}" for c in rows) or "Kuryerlar yo'q. Ular kuryer guruhida /register yuborsin.")


@router.callback_query(PkgCb.filter())
async def on_action(cb: CallbackQuery, callback_data: PkgCb, bot: Bot):
    act = callback_data.action
    async with SessionLocal() as s:
        # 1) kim bosdi? (Telegram ID bo'yicha admin guruhi a'zoligi)
        if not await ensure_admin(bot, s, cb.from_user):
            return await cb.answer("Ruxsat yo'q", show_alert=True)
        # 2) posilkani qulflab o'qiymiz (ikki admin bir vaqtda bossa to'qnashuv bo'lmaydi)
        pkg = await svc.get_package_by_id(s, callback_data.pkg, lock=True, refresh=True)
        if not pkg:
            return await cb.answer("Posilka topilmadi", show_alert=True)
        if pkg.status in (m.DELIVERED, m.CANCELLED) and act != "rf":
            return await cb.answer("Posilka yakunlangan", show_alert=True)

        if act == "rf":
            await cb.answer()
            return await _show(cb, pkg)

        if act == "st":
            target = STATUS_CODES.get(callback_data.arg)
            if not target:
                return await cb.answer("Noma'lum amal", show_alert=True)
            try:
                await svc.change_status(s, pkg, target, actor_role="admin", actor_tg_id=cb.from_user.id)
            except svc.TransitionError:
                return await cb.answer("Bu holatga o'tib bo'lmaydi", show_alert=True)
            await s.commit()
            await cb.answer("Holat yangilandi")

        elif act == "cx":
            await cb.answer()
            return await _show(cb, pkg, f"❓ <b>{pkg.tracking_number}</b> bekor qilinsinmi?", confirm_cancel_kb(pkg.id))

        elif act == "cxy":
            try:
                await svc.change_status(s, pkg, m.CANCELLED, actor_role="admin", actor_tg_id=cb.from_user.id)
            except svc.TransitionError:
                return await cb.answer("Bekor qilib bo'lmaydi", show_alert=True)
            courier = pkg.courier
            await s.commit()
            await cb.answer("Bekor qilindi")
            if courier:
                await send_courier_group(f"❌ {mention(courier)}, <code>{pkg.tracking_number}</code> bekor qilindi.")

        elif act == "as":
            couriers = (await s.execute(select(m.Staff).where(
                m.Staff.role == "courier", m.Staff.is_active.is_(True)))).scalars().all()
            if not couriers:
                return await cb.answer("Kuryer yo'q. Kuryerlar guruhda /register yuborsin.", show_alert=True)
            await cb.answer()
            return await _show(cb, pkg, f"🧑‍✈️ <b>{pkg.tracking_number}</b> uchun kuryerni tanlang:", couriers_kb(pkg.id, couriers))

        elif act == "asg":
            if not callback_data.arg.isdigit():
                return await cb.answer("Noto'g'ri tanlov", show_alert=True)
            courier = await s.get(m.Staff, int(callback_data.arg))
            if not courier or courier.role != "courier" or not courier.is_active:
                return await cb.answer("Kuryer topilmadi", show_alert=True)
            # Kuryer hali ham guruh a'zosimi?
            if not await is_member(bot, settings.COURIER_GROUP_ID, courier.telegram_id):
                courier.is_active = False
                await s.commit()
                return await cb.answer("Kuryer guruhda yo'q - ro'yxatdan chiqarildi", show_alert=True)
            old_id = await svc.assign_courier(s, pkg, courier, admin_tg_id=cb.from_user.id)
            old = await s.get(m.Staff, old_id) if old_id and old_id != courier.id else None
            await s.commit()
            pkg = await svc.get_package_by_id(s, pkg.id, refresh=True)
            await cb.answer("Kuryer tayinlandi")
            ok = await send_courier_group(
                f"🆕 {mention(courier)}, sizga yangi posilka:\n\n{courier_card(pkg)}", courier_kb(pkg))
            if not ok:
                await cb.message.answer("⚠️ Kuryer guruhiga xabar yuborib bo'lmadi (bot guruhda borligini tekshiring).")
            if old:
                await send_courier_group(f"ℹ️ {mention(old)}, <code>{pkg.tracking_number}</code> endi sizga biriktirilmagan.")
        else:
            return await cb.answer("Noma'lum amal", show_alert=True)

        pkg = await svc.get_package_by_id(s, pkg.id, refresh=True)
    await _show(cb, pkg)
    await dispatch_pending()  # mijozlarga darhol yuboramiz
