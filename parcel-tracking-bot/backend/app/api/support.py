"""Smart Support: FAQ javoblari va operatorga murojaat (admin guruhiga yuboriladi)."""
import html
import re

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from .. import models as m
from ..bot import notify
from ..database import get_session
from ..schemas import AskIn, TicketIn
from ..services.packages import get_package, normalize_number
from ..services.serialize import package_to_out
from ..texts import FALLBACK, faq_answer, status_label
from .deps import current_user, rate_limit

router = APIRouter(prefix="/support", tags=["support"])
NUM_IN_TEXT = re.compile(r"\b[A-Za-z0-9][A-Za-z0-9-]{4,31}\b")


@router.post("/ask", dependencies=[Depends(rate_limit(20, 60))])
async def ask(data: AskIn, user: m.User = Depends(current_user), session: AsyncSession = Depends(get_session)):
    """Xabarda posilka raqami bo'lsa - uning holatini ham qaytaradi."""
    pkg = None
    for token in NUM_IN_TEXT.findall(data.message):
        num = normalize_number(token)
        if num and (pkg := await get_package(session, num)):
            break
    answer = faq_answer(data.message, user.language)
    if pkg:
        line = f"{pkg.tracking_number}: {status_label(pkg.status, user.language)}"
        answer = f"{line}\n\n{answer}" if answer else line
    return {
        "answer": answer or FALLBACK[user.language],
        "suggest_ticket": answer is None,
        "package": package_to_out(pkg) if pkg else None,
    }


@router.post("/ticket", dependencies=[Depends(rate_limit(5, 60))])
async def ticket(data: TicketIn, user: m.User = Depends(current_user), session: AsyncSession = Depends(get_session)):
    num = normalize_number(data.tracking_number) or ""
    t = m.SupportTicket(user_id=user.id, tracking_number=num, message=data.message.strip())
    session.add(t)
    await session.commit()
    await notify.send_admin(
        f"🆘 <b>Yangi murojaat #{t.id}</b>\n"
        f"Posilka: <code>{html.escape(num) or '-'}</code>\n\n{html.escape(t.message)}"
    )
    return {"ok": True, "id": t.id}
