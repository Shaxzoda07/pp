"""Telegram xabarlari matnini tayyorlash (HTML, foydalanuvchi matnlari escape qilinadi)."""
from html import escape as e

from .. import models as m
from ..texts import INFO_TEXTS, STATUS_EMOJI, bot_text, status_label


def mention(staff: m.Staff) -> str:
    return f'<a href="tg://user?id={staff.telegram_id}">{e(staff.full_name or "kuryer")}</a>'


def admin_card(pkg: m.Package) -> str:
    lines = [
        f"📦 <b>{e(pkg.tracking_number)}</b>",
        f"{STATUS_EMOJI.get(pkg.status, '')} Holat: <b>{status_label(pkg.status, 'uz')}</b>",
        f"👤 {e(pkg.recipient_name)} · {e(pkg.recipient_phone)}",
        f"📍 {e(pkg.origin)} → {e(pkg.destination)}",
    ]
    if pkg.description:
        lines.append(f"📝 {e(pkg.description)}")
    if pkg.courier:
        state = {"pending": "javob kutilmoqda", "accepted": "qabul qilgan"}.get(pkg.assignment_state, "")
        extra = ", yetkazish boshlangan" if pkg.delivery_started else ""
        lines.append(f"🧑‍✈️ Kuryer: {mention(pkg.courier)} ({state}{extra})")
    else:
        lines.append("🧑‍✈️ Kuryer: tayinlanmagan")
    lines.append(f"🕒 {pkg.updated_at:%d.%m.%Y %H:%M} UTC")
    return "\n".join(lines)


def courier_card(pkg: m.Package) -> str:
    lines = [
        f"📦 <b>{e(pkg.tracking_number)}</b> - {status_label(pkg.status, 'uz')}",
        f"👤 {e(pkg.recipient_name)} · {e(pkg.recipient_phone)}",
        f"📍 {e(pkg.destination)}",
    ]
    if pkg.description:
        lines.append(f"📝 {e(pkg.description)}")
    hint = {
        "pending": "Qabul qilasizmi?",
        "accepted": "📍 Yetkazish paytida joylashuv (Live Location) yuborsangiz, mijoz xaritada ko'radi.",
    }.get(pkg.assignment_state, "")
    if pkg.status in (m.DELIVERED, m.CANCELLED):
        hint = "Yakunlandi."
    return "\n".join(lines + ([hint] if hint else []))


def customer_text(pkg: m.Package, lang: str) -> str:
    lines = [
        f"📦 <b>{e(pkg.tracking_number)}</b>",
        f"{STATUS_EMOJI.get(pkg.status, '')} {bot_text('status', lang)}: <b>{status_label(pkg.status, lang)}</b>",
        f"📍 {bot_text('route', lang)}: {e(pkg.origin)} → {e(pkg.destination)}",
        "",
        f"<b>{bot_text('history', lang)}</b>",
    ]
    visible = [ev for ev in pkg.events if ev.kind in ("status", "info")][-6:]
    for ev in visible:
        text = INFO_TEXTS[ev.note][lang] if ev.kind == "info" and ev.note in INFO_TEXTS else status_label(ev.status, lang)
        lines.append(f"• {ev.created_at:%d.%m %H:%M} - {text}")
    return "\n".join(lines)
