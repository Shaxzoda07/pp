"""Inline tugmalar va callback ma'lumotlari. Callback'lar backend tomonida qayta tekshiriladi."""
from aiogram.filters.callback_data import CallbackData
from aiogram.types import InlineKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder

from .. import models as m
from ..texts import bot_text


class PkgCb(CallbackData, prefix="pk"):
    action: str       # rf, st, cx, cxy, as, asg, acc, rej, go, done
    pkg: int
    arg: str = ""


class SubCb(CallbackData, prefix="sb"):
    action: str       # on | off
    pkg: int


class LangCb(CallbackData, prefix="lg"):
    code: str


def admin_kb(pkg: m.Package) -> InlineKeyboardMarkup | None:
    if pkg.status in (m.DELIVERED, m.CANCELLED):
        return None
    b = InlineKeyboardBuilder()
    if pkg.status == m.ACCEPTED:
        b.button(text="⚙️ Qayta ishlanmoqda", callback_data=PkgCb(action="st", pkg=pkg.id, arg="pr"))
    if pkg.status in (m.PROCESSING, m.PROBLEM):
        b.button(text="🚚 Yo'lda", callback_data=PkgCb(action="st", pkg=pkg.id, arg="tr"))
    if pkg.status == m.PROBLEM:
        b.button(text="⚙️ Qayta ishlanmoqda", callback_data=PkgCb(action="st", pkg=pkg.id, arg="pr"))
    b.button(text="🔁 Qayta tayinlash" if pkg.courier_id else "🧑‍✈️ Kuryer tayinlash",
             callback_data=PkgCb(action="as", pkg=pkg.id))
    if pkg.status != m.PROBLEM:
        b.button(text="⚠️ Muammo", callback_data=PkgCb(action="st", pkg=pkg.id, arg="pb"))
    b.button(text="❌ Bekor qilish", callback_data=PkgCb(action="cx", pkg=pkg.id))
    b.button(text="🔄 Yangilash", callback_data=PkgCb(action="rf", pkg=pkg.id))
    b.adjust(2)
    return b.as_markup()


def confirm_cancel_kb(pkg_id: int) -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    b.button(text="Ha, bekor qilish", callback_data=PkgCb(action="cxy", pkg=pkg_id))
    b.button(text="Yo'q", callback_data=PkgCb(action="rf", pkg=pkg_id))
    b.adjust(2)
    return b.as_markup()


def couriers_kb(pkg_id: int, couriers: list[m.Staff]) -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    for c in couriers:
        b.button(text=c.full_name or str(c.telegram_id),
                 callback_data=PkgCb(action="asg", pkg=pkg_id, arg=str(c.id)))
    b.button(text="⬅️ Orqaga", callback_data=PkgCb(action="rf", pkg=pkg_id))
    b.adjust(1)
    return b.as_markup()


def courier_kb(pkg: m.Package) -> InlineKeyboardMarkup | None:
    b = InlineKeyboardBuilder()
    if pkg.status in (m.DELIVERED, m.CANCELLED) or not pkg.courier_id:
        return None
    if pkg.assignment_state == "pending":
        b.button(text="✅ Qabul qilish", callback_data=PkgCb(action="acc", pkg=pkg.id))
        b.button(text="🚫 Rad etish", callback_data=PkgCb(action="rej", pkg=pkg.id))
    elif pkg.assignment_state == "accepted" and not pkg.delivery_started:
        b.button(text="🚀 Yetkazishni boshlash", callback_data=PkgCb(action="go", pkg=pkg.id))
    elif pkg.assignment_state == "accepted" and pkg.delivery_started:
        b.button(text="📬 Yetkazildi", callback_data=PkgCb(action="done", pkg=pkg.id))
    else:
        return None
    b.adjust(2)
    return b.as_markup()


def subscribe_kb(pkg_id: int, subscribed: bool, lang: str) -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    if subscribed:
        b.button(text=bot_text("unsubscribe", lang), callback_data=SubCb(action="off", pkg=pkg_id))
    else:
        b.button(text=bot_text("subscribe", lang), callback_data=SubCb(action="on", pkg=pkg_id))
    return b.as_markup()


def lang_kb() -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    for code, label in (("uz", "🇺🇿 O'zbekcha"), ("en", "🇬🇧 English"), ("ru", "🇷🇺 Русский")):
        b.button(text=label, callback_data=LangCb(code=code))
    b.adjust(3)
    return b.as_markup()
