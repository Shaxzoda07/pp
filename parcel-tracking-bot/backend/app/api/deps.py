"""API bog'liqliklari: foydalanuvchini tokendan aniqlash va oddiy rate limit."""
import time
from collections import defaultdict, deque

from fastapi import Depends, Header, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..database import get_session
from ..models import User


async def current_user(
    x_client_token: str | None = Header(default=None, alias="X-Client-Token"),
    session: AsyncSession = Depends(get_session),
) -> User:
    """Brauzer tokeni (localStorage) orqali foydalanuvchini topadi."""
    if not x_client_token or not (20 <= len(x_client_token) <= 64):
        raise HTTPException(401, "Missing or invalid client token")
    user = (await session.execute(select(User).where(User.client_token == x_client_token))).scalar_one_or_none()
    if not user:
        raise HTTPException(401, "Unknown client token")
    return user


_hits: dict[str, deque] = defaultdict(deque)


def rate_limit(limit: int = 30, window: int = 60):
    """IP bo'yicha oddiy xotirada ishlaydigan limit (bitta instansiya uchun yetarli)."""
    async def checker(request: Request) -> None:
        fwd = request.headers.get("x-forwarded-for", "")
        ip = fwd.split(",")[0].strip() or (request.client.host if request.client else "?")
        now, q = time.monotonic(), _hits[f"{request.url.path}:{ip}"]
        while q and now - q[0] > window:
            q.popleft()
        if len(q) >= limit:
            raise HTTPException(429, "Too many requests")
        q.append(now)
    return checker
