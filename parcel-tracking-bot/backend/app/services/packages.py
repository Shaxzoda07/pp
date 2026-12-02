"""Posilka biznes-mantig'i: raqam yaratish, holat o'tishlari, bildirishnoma yaratish.

Bu modul web API va Telegram bot tomonidan BIR XIL ishlatiladi, shuning uchun
ikkala tomonda ham ma'lumotlar har doim mos keladi.
"""
import re
import secrets
import string

from sqlalchemy import select

from .. import models as m
from ..models import utcnow
from ..texts import build_notification

TRACK_RE = re.compile(r"^[A-Z0-9][A-Z0-9-]{4,31}$")
DEMO_PREFIX = "DEMO-"  # demo ma'lumotlar haqiqiy bazaga hech qachon kirmasligi uchun

# Ruxsat etilgan holat o'tishlari
ALLOWED: dict[str, set[str]] = {
    m.ACCEPTED: {m.PROCESSING, m.HANDED_TO_COURIER, m.CANCELLED, m.PROBLEM},
    m.PROCESSING: {m.IN_TRANSIT, m.HANDED_TO_COURIER, m.CANCELLED, m.PROBLEM},
    m.IN_TRANSIT: {m.HANDED_TO_COURIER, m.CANCELLED, m.PROBLEM},
    m.HANDED_TO_COURIER: {m.DELIVERED, m.IN_TRANSIT, m.CANCELLED, m.PROBLEM},
    m.PROBLEM: {m.PROCESSING, m.IN_TRANSIT, m.HANDED_TO_COURIER, m.CANCELLED},
    m.DELIVERED: set(),
    m.CANCELLED: set(),
}


class TransitionError(ValueError):
    """Ruxsat etilmagan holat o'tishi."""


def normalize_number(raw: str | None) -> str | None:
    """Foydalanuvchi kiritgan raqamni tozalaydi va validatsiya qiladi. Noto'g'ri bo'lsa None."""
    if not raw:
        return None
    value = raw.strip().upper().replace(" ", "")
    if not TRACK_RE.match(value) or value.startswith(DEMO_PREFIX):
        return None
    return value


def _generate_number() -> str:
    alphabet = string.ascii_uppercase.replace("O", "").replace("I", "") + "23456789"
    return "PT-" + "".join(secrets.choice(alphabet) for _ in range(8))


async def get_package(session, number: str, lock: bool = False, refresh: bool = False):
    stmt = select(m.Package).where(m.Package.tracking_number == number)
    if lock:
        stmt = stmt.with_for_update()
    if refresh:
        stmt = stmt.execution_options(populate_existing=True)
    return (await session.execute(stmt)).scalar_one_or_none()


async def get_package_by_id(session, pkg_id: int, lock: bool = False, refresh: bool = False):
    stmt = select(m.Package).where(m.Package.id == pkg_id)
    if lock:
        stmt = stmt.with_for_update()
    if refresh:
        stmt = stmt.execution_options(populate_existing=True)
    return (await session.execute(stmt)).scalar_one_or_none()


async def create_package(session, *, recipient_name, recipient_phone, origin, destination,
                         description="", created_by_tg=None):
    """Yangi posilka yaratadi va 'qabul qilindi' hodisasini yozadi."""
    for _ in range(10):
        number = _generate_number()
        if not await get_package(session, number):
            break
    pkg = m.Package(
        tracking_number=number, recipient_name=recipient_name, recipient_phone=recipient_phone,
        origin=origin, destination=destination, description=description, created_by_tg=created_by_tg,
    )
    session.add(pkg)
    await session.flush()
    session.add(m.PackageEvent(package_id=pkg.id, status=m.ACCEPTED, actor_role="admin", actor_tg_id=created_by_tg))
    await session.flush()
    return await get_package_by_id(session, pkg.id, refresh=True)


async def _notify_subscribers(session, pkg, ev) -> None:
    """Har bir obunachi uchun (o'z tilida) bildirishnoma yozuvini yaratadi.
    Telegramga yuborishni scheduler / dispatch_pending bajaradi."""
    rows = (await session.execute(
        select(m.User).join(m.Subscription, m.Subscription.user_id == m.User.id)
        .where(m.Subscription.package_id == pkg.id)
    )).scalars().all()
    for user in rows:
        title, body = build_notification(user.language, pkg.tracking_number, ev.status, ev.kind, ev.note)
        session.add(m.Notification(
            user_id=user.id, package_id=pkg.id, tracking_number=pkg.tracking_number,
            status=ev.status, title=title, body=body,
            # Telegram ulanmagan foydalanuvchiga yuborilmaydi
            sent_telegram=user.telegram_id is None,
        ))


async def change_status(session, pkg, new_status, *, actor_role, actor_tg_id=None, note=""):
    """Holatni o'zgartiradi (o'tish qoidalari tekshiriladi), tarixga yozadi, mijozlarni ogohlantiradi."""
    if new_status not in ALLOWED.get(pkg.status, set()):
        raise TransitionError(f"{pkg.status} -> {new_status}")
    pkg.status = new_status
    pkg.updated_at = utcnow()
    pkg.stuck_alerted = False
    if new_status == m.DELIVERED:
        pkg.delivered_at = utcnow()
    ev = m.PackageEvent(package_id=pkg.id, status=new_status, kind="status", note=note,
                        actor_role=actor_role, actor_tg_id=actor_tg_id)
    session.add(ev)
    await _notify_subscribers(session, pkg, ev)
    await session.flush()
    return ev


async def add_info_event(session, pkg, note, *, actor_role, actor_tg_id=None):
    """Holat o'zgarmaydi, lekin mijoz xabardor qilinadi (masalan: yetkazish boshlandi)."""
    pkg.updated_at = utcnow()
    ev = m.PackageEvent(package_id=pkg.id, status=pkg.status, kind="info", note=note,
                        actor_role=actor_role, actor_tg_id=actor_tg_id)
    session.add(ev)
    await _notify_subscribers(session, pkg, ev)
    await session.flush()
    return ev


def add_log(session, pkg, note, *, actor_role, actor_tg_id=None) -> None:
    """Ichki yozuv (mijozga ko'rinmaydi, bildirishnoma yuborilmaydi)."""
    session.add(m.PackageEvent(package_id=pkg.id, status=pkg.status, kind="log", note=note,
                               actor_role=actor_role, actor_tg_id=actor_tg_id))


async def assign_courier(session, pkg, courier, *, admin_tg_id):
    """Kuryerni tayinlaydi / qayta tayinlaydi. Eski kuryer ID'sini qaytaradi (xabar berish uchun)."""
    if pkg.status in (m.DELIVERED, m.CANCELLED):
        raise TransitionError("closed")
    old_courier_id = pkg.courier_id
    pkg.courier_id = courier.id
    pkg.assignment_state = "pending"
    pkg.delivery_started = False
    pkg.updated_at = utcnow()
    add_log(session, pkg, f"courier_assigned:{courier.id}", actor_role="admin", actor_tg_id=admin_tg_id)
    # Kuryerga topshirilgan posilka qayta tayinlansa - holat "yo'lda"ga qaytadi
    if pkg.status == m.HANDED_TO_COURIER:
        await change_status(session, pkg, m.IN_TRANSIT, actor_role="admin", actor_tg_id=admin_tg_id)
    await session.flush()
    return old_courier_id
