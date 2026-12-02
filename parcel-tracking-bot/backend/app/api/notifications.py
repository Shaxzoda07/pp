"""Web bildirishnomalar (Telegramga ketgan xabarlar bilan bir xil yozuvlar)."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from .. import models as m
from ..database import get_session
from ..schemas import NotificationOut
from .deps import current_user

router = APIRouter(prefix="/notifications", tags=["notifications"])


@router.get("")
async def list_notifications(user: m.User = Depends(current_user), session: AsyncSession = Depends(get_session)):
    rows = (await session.execute(
        select(m.Notification).where(m.Notification.user_id == user.id)
        .order_by(m.Notification.id.desc()).limit(100)
    )).scalars().all()
    unread = (await session.execute(
        select(func.count()).select_from(m.Notification)
        .where(m.Notification.user_id == user.id, m.Notification.is_read.is_(False))
    )).scalar_one()
    items = [NotificationOut(id=n.id, tracking_number=n.tracking_number, status=n.status, title=n.title,
                             body=n.body, is_read=n.is_read, created_at=n.created_at) for n in rows]
    return {"unread": unread, "items": items}


@router.post("/read-all")
async def read_all(user: m.User = Depends(current_user), session: AsyncSession = Depends(get_session)):
    await session.execute(update(m.Notification).where(m.Notification.user_id == user.id).values(is_read=True))
    await session.commit()
    return {"ok": True}


@router.post("/{notif_id}/read")
async def read_one(notif_id: int, user: m.User = Depends(current_user), session: AsyncSession = Depends(get_session)):
    n = await session.get(m.Notification, notif_id)
    if not n or n.user_id != user.id:  # boshqa foydalanuvchi bildirishnomasiga tegib bo'lmaydi
        raise HTTPException(404, "Not found")
    n.is_read = True
    await session.commit()
    return {"ok": True}
