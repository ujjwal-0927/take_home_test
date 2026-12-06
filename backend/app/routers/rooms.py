from datetime import date as DateType, datetime, time, timedelta
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from ..db import get_db
from ..models import Booking, Room, User
from ..scheduling import overlaps
from ..schemas import RoomIn, RoomOut

router = APIRouter(prefix="/rooms", tags=["rooms"])

IST = ZoneInfo("Asia/Kolkata")
WORK_START = time(9, 30)
WORK_END = time(18, 30)
LUNCH_START = time(13, 0)
LUNCH_END = time(14, 0)


class SuggestSlotsIn(BaseModel):
    requester_id: int
    attendee_ids: list[int] = Field(default_factory=list)
    duration_minutes: int = Field(..., ge=15, le=240)
    date: DateType


class SuggestedSlot(BaseModel):
    start: str
    end: str


class SuggestSlotsOut(BaseModel):
    slots: list[SuggestedSlot]


def _as_ist(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=IST)
    return dt.astimezone(IST)


def _room_occupied_end(booking: Booking) -> datetime:
    start = _as_ist(booking.start)
    end = _as_ist(booking.end)
    mins = (end - start).total_seconds() / 60
    return end + timedelta(minutes=15) if mins > 60 else end


@router.get("", response_model=list[RoomOut])
def list_rooms(db: Session = Depends(get_db)):
    return db.scalars(select(Room).order_by(Room.id)).all()


@router.post("", response_model=RoomOut, status_code=201)
def create_room(payload: RoomIn, db: Session = Depends(get_db)):
    existing = db.scalar(select(Room).where(Room.name == payload.name))
    if existing:
        raise HTTPException(status_code=409, detail="Room name already exists")
    room = Room(name=payload.name, capacity=payload.capacity)
    db.add(room)
    db.commit()
    db.refresh(room)
    return room


@router.post("/{room_id}/suggest", response_model=SuggestSlotsOut)
def suggest_slots(room_id: int, payload: SuggestSlotsIn, db: Session = Depends(get_db)):
    if payload.duration_minutes % 15 != 0:
        raise HTTPException(status_code=422, detail="duration_minutes must be a multiple of 15")

    room = db.get(Room, room_id)
    if room is None:
        raise HTTPException(status_code=404, detail="Room not found")

    requester = db.get(User, payload.requester_id)
    if requester is None:
        raise HTTPException(status_code=404, detail="Requester not found")

    attendee_ids = set(payload.attendee_ids)
    if attendee_ids:
        found_attendees = db.scalars(select(User.id).where(User.id.in_(attendee_ids))).all()
        if len(found_attendees) != len(attendee_ids):
            raise HTTPException(status_code=400, detail="Unknown attendee")

    if requester.role == "intern" and room.name.strip().lower() == "board room":
        return SuggestSlotsOut(slots=[])

    if payload.date.weekday() >= 5:
        return SuggestSlotsOut(slots=[])

    day_start = datetime.combine(payload.date, WORK_START, tzinfo=IST)
    day_end = datetime.combine(payload.date, WORK_END, tzinfo=IST)
    lunch_start = datetime.combine(payload.date, LUNCH_START, tzinfo=IST)
    lunch_end = datetime.combine(payload.date, LUNCH_END, tzinfo=IST)

    involved_ids = attendee_ids | {payload.requester_id}
    duration = timedelta(minutes=payload.duration_minutes)
    step = timedelta(minutes=15)

    room_bookings = db.scalars(
        select(Booking).where(
            Booking.room_id == room.id,
            Booking.end > (day_start - timedelta(minutes=15)).replace(tzinfo=None),
            Booking.start < day_end.replace(tzinfo=None),
        )
    ).all()

    all_day_bookings = db.scalars(
        select(Booking)
        .options(selectinload(Booking.attendees))
        .where(
            Booking.end > day_start.replace(tzinfo=None),
            Booking.start < day_end.replace(tzinfo=None),
        )
    ).all()

    slots: list[SuggestedSlot] = []
    cur = day_start

    while cur + duration <= day_end:
        end = cur + duration
        room_block_end = end + timedelta(minutes=15) if payload.duration_minutes > 60 else end

        lunch_blocked = (
            payload.duration_minutes > 30
            and overlaps(cur, end, lunch_start, lunch_end)
        )

        room_blocked = any(
            overlaps(cur, room_block_end, _as_ist(b.start), _room_occupied_end(b))
            for b in room_bookings
        )

        attendee_blocked = False
        if not lunch_blocked and not room_blocked:
            for b in all_day_bookings:
                b_users = {b.creator_id} | {u.id for u in b.attendees}
                if (b_users & involved_ids) and overlaps(cur, end, _as_ist(b.start), _as_ist(b.end)):
                    attendee_blocked = True
                    break

        if not (lunch_blocked or room_blocked or attendee_blocked):
            slots.append(SuggestedSlot(start=cur.isoformat(), end=end.isoformat()))
            if len(slots) == 3:
                break

        cur += step

    return SuggestSlotsOut(slots=slots)