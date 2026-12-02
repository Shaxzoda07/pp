"""Posilkalarni kuzatish, obuna bo'lish va 'My Packages'."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from .. import models as m
from ..database import get_session
from ..schemas import PackageOut
from ..services.packages import get_package, normalize_number
from ..services.serialize import package_to_out
from .deps import current_user, rate_limit

router = APIRouter(prefix="/packages", tags=["packages"])


async def _subscribed_ids(session, user_id: int) -> set[int]:
    rows = await session.execute(select(m.Subscription.package_id).where(m.Subscription.user_id == user_id))
    return set(rows.scalars().all())


@router.get("/track/{number}", response_model=PackageOut, dependencies=[Depends(rate_limit(30, 60))])
async def track(number: str, session: AsyncSession = Depends(get_session)):
    """Raqam bo'yicha ommaviy qidiruv (shaxsiy ma'lumotlar maskalangan)."""
    num = normalize_number(number)
    if not num:
        raise HTTPException(422, "Invalid tracking number")
    pkg = await get_package(session, num)
    if not pkg:
        raise HTTPException(404, "Package not found")
    return package_to_out(pkg)


@router.get("/mine", response_model=list[PackageOut])
async def mine(user: m.User = Depends(current_user), session: AsyncSession = Depends(get_session)):
    pkgs = (await session.execute(
        select(m.Package).join(m.Subscription, m.Subscription.package_id == m.Package.id)
        .where(m.Subscription.user_id == user.id).order_by(m.Package.updated_at.desc())
    )).scalars().all()
    return [package_to_out(p, subscribed=True) for p in pkgs]


@router.get("/mine/{number}", response_model=PackageOut, dependencies=[Depends(rate_limit(60, 60))])
async def mine_one(number: str, user: m.User = Depends(current_user), session: AsyncSession = Depends(get_session)):
    """Track sahifasi uchun: obuna holati bilan birga."""
    num = normalize_number(number)
    pkg = await get_package(session, num) if num else None
    if not pkg:
        raise HTTPException(404, "Package not found")
    return package_to_out(pkg, pkg.id in await _subscribed_ids(session, user.id))


@router.post("/{number}/subscribe", response_model=PackageOut)
async def subscribe(number: str, user: m.User = Depends(current_user), session: AsyncSession = Depends(get_session)):
    num = normalize_number(number)
    pkg = await get_package(session, num) if num else None
    if not pkg:
        raise HTTPException(404, "Package not found")
    if pkg.id not in await _subscribed_ids(session, user.id):
        session.add(m.Subscription(user_id=user.id, package_id=pkg.id))
        await session.commit()
    return package_to_out(pkg, True)


@router.delete("/{number}/subscribe", response_model=PackageOut)
async def unsubscribe(number: str, user: m.User = Depends(current_user), session: AsyncSession = Depends(get_session)):
    num = normalize_number(number)
    pkg = await get_package(session, num) if num else None
    if not pkg:
        raise HTTPException(404, "Package not found")
    sub = (await session.execute(select(m.Subscription).where(
        m.Subscription.user_id == user.id, m.Subscription.package_id == pkg.id))).scalar_one_or_none()
    if sub:
        await session.delete(sub)
        await session.commit()
    return package_to_out(pkg, False)
