"""Ma'lumotlar bazasi modellari."""
from datetime import datetime, timezone

from sqlalchemy import BigInteger, Boolean, DateTime, Float, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .database import Base


def utcnow() -> datetime:
    """Bazada barcha vaqtlar UTC (timezone'siz) saqlanadi."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


# Posilka holatlari (matn sifatida saqlanadi - migratsiyasiz kengaytirish oson)
ACCEPTED = "accepted"
PROCESSING = "processing"
IN_TRANSIT = "in_transit"
HANDED_TO_COURIER = "handed_to_courier"
DELIVERED = "delivered"
CANCELLED = "cancelled"
PROBLEM = "problem"
ALL_STATUSES = [ACCEPTED, PROCESSING, IN_TRANSIT, HANDED_TO_COURIER, DELIVERED, CANCELLED, PROBLEM]
ACTIVE_STATUSES = [ACCEPTED, PROCESSING, IN_TRANSIT, HANDED_TO_COURIER, PROBLEM]


class User(Base):
    """Mijoz: web (client_token) va/yoki Telegram (telegram_id) orqali."""
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    client_token: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    telegram_id: Mapped[int | None] = mapped_column(BigInteger, unique=True, nullable=True)
    language: Mapped[str] = mapped_column(String(2), default="uz")
    link_code: Mapped[str | None] = mapped_column(String(12), index=True, nullable=True)
    link_code_expires: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class Staff(Base):
    """Admin va kuryerlar (Telegram ID orqali tekshiriladi)."""
    __tablename__ = "staff"
    __table_args__ = (UniqueConstraint("telegram_id", "role", name="uq_staff_tg_role"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    telegram_id: Mapped[int] = mapped_column(BigInteger, index=True)
    role: Mapped[str] = mapped_column(String(10))  # "admin" | "courier"
    full_name: Mapped[str] = mapped_column(String(120), default="")
    username: Mapped[str | None] = mapped_column(String(64), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class Package(Base):
    __tablename__ = "packages"

    id: Mapped[int] = mapped_column(primary_key=True)
    tracking_number: Mapped[str] = mapped_column(String(32), unique=True, index=True)
    status: Mapped[str] = mapped_column(String(24), default=ACCEPTED, index=True)
    recipient_name: Mapped[str] = mapped_column(String(80))
    recipient_phone: Mapped[str] = mapped_column(String(24))
    origin: Mapped[str] = mapped_column(String(120))
    destination: Mapped[str] = mapped_column(String(120))
    description: Mapped[str] = mapped_column(String(200), default="")

    courier_id: Mapped[int | None] = mapped_column(ForeignKey("staff.id"), nullable=True)
    # "none" | "pending" (kuryer javobini kutmoqda) | "accepted"
    assignment_state: Mapped[str] = mapped_column(String(10), default="none")
    delivery_started: Mapped[bool] = mapped_column(Boolean, default=False)

    last_lat: Mapped[float | None] = mapped_column(Float, nullable=True)
    last_lng: Mapped[float | None] = mapped_column(Float, nullable=True)
    last_location_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    stuck_alerted: Mapped[bool] = mapped_column(Boolean, default=False)
    created_by_tg: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    delivered_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    courier: Mapped["Staff | None"] = relationship(lazy="selectin")
    events: Mapped[list["PackageEvent"]] = relationship(
        lazy="selectin", order_by="PackageEvent.id", cascade="all, delete-orphan"
    )


class PackageEvent(Base):
    """Posilka tarixi. kind: status (holat o'zgardi) | info (mijozga xabar) | log (ichki) | location."""
    __tablename__ = "package_events"

    id: Mapped[int] = mapped_column(primary_key=True)
    package_id: Mapped[int] = mapped_column(ForeignKey("packages.id", ondelete="CASCADE"), index=True)
    kind: Mapped[str] = mapped_column(String(10), default="status")
    status: Mapped[str] = mapped_column(String(24))
    note: Mapped[str] = mapped_column(String(300), default="")
    actor_role: Mapped[str] = mapped_column(String(10), default="system")
    actor_tg_id: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    lat: Mapped[float | None] = mapped_column(Float, nullable=True)
    lng: Mapped[float | None] = mapped_column(Float, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class Subscription(Base):
    """Foydalanuvchi kuzatayotgan posilkalar ("My Packages")."""
    __tablename__ = "subscriptions"
    __table_args__ = (UniqueConstraint("user_id", "package_id", name="uq_sub"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    package_id: Mapped[int] = mapped_column(ForeignKey("packages.id", ondelete="CASCADE"), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class Notification(Base):
    __tablename__ = "notifications"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    package_id: Mapped[int | None] = mapped_column(ForeignKey("packages.id", ondelete="SET NULL"), nullable=True)
    tracking_number: Mapped[str] = mapped_column(String(32), default="")
    status: Mapped[str] = mapped_column(String(24), default="")
    title: Mapped[str] = mapped_column(String(160))
    body: Mapped[str] = mapped_column(String(400), default="")
    is_read: Mapped[bool] = mapped_column(Boolean, default=False)
    sent_telegram: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class SupportTicket(Base):
    __tablename__ = "support_tickets"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    tracking_number: Mapped[str] = mapped_column(String(32), default="")
    message: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(10), default="open")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
