"""Modelni API javobiga aylantirish. Ommaviy qidiruvda shaxsiy ma'lumotlar yashiriladi."""
from .. import models as m
from ..schemas import EventOut, PackageOut, TrackPoint


def mask_name(name: str) -> str:
    """'Aziz Karimov' -> 'A*** K***' (telefon umuman qaytarilmaydi)."""
    return " ".join(w[0] + "***" for w in name.split() if w)


def package_to_out(pkg: m.Package, subscribed: bool = False) -> PackageOut:
    # Mijozga faqat status va info hodisalari ko'rinadi
    visible = [e for e in pkg.events if e.kind in ("status", "info")]
    points = [e for e in pkg.events if e.lat is not None and e.lng is not None][-200:]
    show_courier = pkg.courier and pkg.assignment_state == "accepted"
    return PackageOut(
        tracking_number=pkg.tracking_number, status=pkg.status,
        recipient_name=mask_name(pkg.recipient_name),
        origin=pkg.origin, destination=pkg.destination, description=pkg.description,
        created_at=pkg.created_at, updated_at=pkg.updated_at, delivered_at=pkg.delivered_at,
        # Kuryerning faqat ismi (familiyasiz) ko'rsatiladi
        courier_name=(pkg.courier.full_name.split()[0] if show_courier and pkg.courier.full_name else None),
        last_lat=pkg.last_lat, last_lng=pkg.last_lng,
        events=[EventOut(id=e.id, status=e.status, kind=e.kind, note=e.note, created_at=e.created_at) for e in visible],
        track=[TrackPoint(lat=e.lat, lng=e.lng, at=e.created_at) for e in points],
        subscribed=subscribed,
    )
