"""Pydantic sxemalar: kirish validatsiyasi va chiqish formatlari."""
from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, Field, PlainSerializer, field_validator

# Bazadagi UTC vaqtni "Z" bilan qaytaradi (frontend to'g'ri o'qishi uchun)
UtcDt = Annotated[datetime, PlainSerializer(lambda d: d.isoformat() + "Z", return_type=str)]
UtcDtOpt = Annotated[
    datetime | None, PlainSerializer(lambda d: d.isoformat() + "Z" if d else None, return_type=str | None)
]

PHONE_RE = r"^\+?[0-9 ()\-]{7,20}$"


class PackageCreate(BaseModel):
    """Admin /new buyrug'idan kelgan ma'lumotlar validatsiyasi."""
    recipient_name: str = Field(min_length=2, max_length=80)
    recipient_phone: str = Field(pattern=PHONE_RE)
    origin: str = Field(min_length=2, max_length=120)
    destination: str = Field(min_length=2, max_length=120)
    description: str = Field(default="", max_length=200)

    @field_validator("recipient_name", "origin", "destination", "description", mode="before")
    @classmethod
    def _strip(cls, v):
        return v.strip() if isinstance(v, str) else v


class EventOut(BaseModel):
    id: int
    status: str
    kind: str
    note: str
    created_at: UtcDt


class TrackPoint(BaseModel):
    lat: float
    lng: float
    at: UtcDt


class PackageOut(BaseModel):
    tracking_number: str
    status: str
    recipient_name: str  # maskalangan
    origin: str
    destination: str
    description: str
    created_at: UtcDt
    updated_at: UtcDt
    delivered_at: UtcDtOpt
    courier_name: str | None
    last_lat: float | None
    last_lng: float | None
    events: list[EventOut]
    track: list[TrackPoint]
    subscribed: bool = False


class UserOut(BaseModel):
    token: str | None = None
    language: str
    telegram_linked: bool


class UserPatch(BaseModel):
    language: str = Field(pattern="^(uz|en|ru)$")


class NotificationOut(BaseModel):
    id: int
    tracking_number: str
    status: str
    title: str
    body: str
    is_read: bool
    created_at: UtcDt


class AskIn(BaseModel):
    message: str = Field(min_length=1, max_length=500)


class TicketIn(BaseModel):
    message: str = Field(min_length=5, max_length=1000)
    tracking_number: str = Field(default="", max_length=32)
