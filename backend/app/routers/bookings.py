from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from ..db import get_db
from ..models import Booking, Room, User
from ..scheduling import overlaps
from ..schemas import BookingIn, BookingOut

router = APIRouter(prefix="/bookings", tags=["bookings"])
IST = ZoneInfo("Asia/Kolkata")


def _normalize_for_db(dt: datetime) -> datetime:
    if dt.tzinfo is not None:
        return dt.astimezone(IST).replace(tzinfo=None)
    return dt


@router.get("", response_model=list[BookingOut])
def list_bookings(
    date: date | None = None,
    room_id: int | None = None,
    db: Session = Depends(get_db),
):
    query = (
        select(Booking)
        .options(selectinload(Booking.attendees), selectinload(Booking.room))
        .order_by(Booking.start)
    )
    if date is not None:
        day_start = datetime.combine(date, time.min)
        query = query.where(Booking.start >= day_start, Booking.start < day_start + timedelta(days=1))
    if room_id is not None:
        query = query.where(Booking.room_id == room_id)
    return db.scalars(query).all()


@router.post("", response_model=BookingOut, status_code=201)
def create_booking(payload: BookingIn, db: Session = Depends(get_db)):
    if payload.end <= payload.start:
        raise HTTPException(status_code=422, detail="end must be after start")

    if db.get(User, payload.creator_id) is None:
        raise HTTPException(status_code=404, detail="Creator not found")

    attendee_ids = set(payload.attendee_ids)
    attendees = db.scalars(select(User).where(User.id.in_(attendee_ids))).all()
    if len(attendees) != len(attendee_ids):
        raise HTTPException(status_code=400, detail="Unknown attendee")

    start_dt = _normalize_for_db(payload.start)
    end_dt = _normalize_for_db(payload.end)

    locked_room = db.scalar(
        select(Room).where(Room.id == payload.room_id).with_for_update()
    )
    if locked_room is None:
        raise HTTPException(status_code=404, detail="Room not found")

    existing = db.scalars(
        select(Booking).where(Booking.room_id == locked_room.id)
    ).all()
    for other in existing:
        other_start = _normalize_for_db(other.start)
        other_end = _normalize_for_db(other.end)
        if overlaps(other_start, other_end, start_dt, end_dt):
            raise HTTPException(status_code=409, detail="Room is already booked for that time")

    booking = Booking(
        room_id=locked_room.id,
        creator_id=payload.creator_id,
        title=payload.title,
        start=start_dt,
        end=end_dt,
        attendees=list(attendees),
    )
    db.add(booking)
    db.commit()
    db.refresh(booking)
    return booking