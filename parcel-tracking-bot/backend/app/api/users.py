"""Foydalanuvchi: tokenni yaratish, til, Telegram bilan bog'lash kodi."""
import secrets
from datetime import timedelta

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from ..bot import instance
from ..database import get_session
from ..models import User, utcnow
from ..schemas import UserOut, UserPatch
from .deps import current_user, rate_limit

router = APIRouter(prefix="/users", tags=["users"])
_CODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"


@router.post("/init", response_model=UserOut, dependencies=[Depends(rate_limit(10, 60))])
async def init_user(session: AsyncSession = Depends(get_session)):
    """Birinchi kirishda anonim foydalanuvchi va maxfiy token yaratadi."""
    user = User(client_token=secrets.token_urlsafe(32))
    session.add(user)
    await session.commit()
    return UserOut(token=user.client_token, language=user.language, telegram_linked=False)


@router.get("/me", response_model=UserOut)
async def me(user: User = Depends(current_user)):
    return UserOut(language=user.language, telegram_linked=user.telegram_id is not None)


@router.patch("/me", response_model=UserOut)
async def patch_me(data: UserPatch, user: User = Depends(current_user), session: AsyncSession = Depends(get_session)):
    user.language = data.language
    await session.commit()
    return UserOut(language=user.language, telegram_linked=user.telegram_id is not None)


@router.post("/link-code", dependencies=[Depends(rate_limit(10, 60))])
async def link_code(user: User = Depends(current_user), session: AsyncSession = Depends(get_session)):
    """10 daqiqa amal qiladigan bir martalik kod. Botga /link KOD yuboriladi."""
    user.link_code = "".join(secrets.choice(_CODE_ALPHABET) for _ in range(8))
    user.link_code_expires = utcnow() + timedelta(minutes=10)
    await session.commit()
    return {"code": user.link_code, "expires_in": 600, "bot_username": instance.bot_username}
