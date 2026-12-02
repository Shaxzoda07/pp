"""Analytics: foydalanuvchi kuzatayotgan posilkalar statistikasi (Recharts uchun)."""
from collections import Counter
from datetime import timedelta

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from .. import models as m
from ..database import get_session
from .deps import current_user

router = APIRouter(prefix="/analytics", tags=["analytics"])


@router.get("")
async def analytics(user: m.User = Depends(current_user), session: AsyncSession = Depends(get_session)):
    pkgs = (await session.execute(
        select(m.Package).join(m.Subscription, m.Subscription.package_id == m.Package.id)
        .where(m.Subscription.user_id == user.id)
    )).scalars().all()

    by_status = Counter(p.status for p in pkgs)
    delivered = [p for p in pkgs if p.delivered_at]
    hours = [(p.delivered_at - p.created_at).total_seconds() / 3600 for p in delivered]

    today = m.utcnow().date()
    days = [today - timedelta(days=i) for i in range(13, -1, -1)]
    created = Counter(p.created_at.date() for p in pkgs)
    done = Counter(p.delivered_at.date() for p in delivered)

    return {
        "total": len(pkgs),
        "active": sum(1 for p in pkgs if p.status in m.ACTIVE_STATUSES),
        "delivered": by_status.get(m.DELIVERED, 0),
        "problems": by_status.get(m.PROBLEM, 0),
        "avg_delivery_hours": round(sum(hours) / len(hours), 1) if hours else None,
        "by_status": [{"status": s, "count": by_status.get(s, 0)} for s in m.ALL_STATUSES],
        "daily": [{"date": d.isoformat(), "created": created.get(d, 0), "delivered": done.get(d, 0)} for d in days],
    }
