from datetime import datetime
from zoneinfo import ZoneInfo

IST = ZoneInfo("Asia/Kolkata")


def test_back_to_back_bookings_allowed(client):
    room_res = client.post("/rooms", json={"name": "Focus Room A", "capacity": 4})
    assert room_res.status_code in (200, 201)
    room_id = room_res.json()["id"]

    users_res = client.get("/users")
    assert users_res.status_code == 200
    users = users_res.json()
    assert len(users) > 0
    user_id = users[0]["id"]

    first = client.post(
        "/bookings",
        json={
            "room_id": room_id,
            "creator_id": user_id,
            "attendee_ids": [],
            "title": "Slot One",
            "start": datetime(2026, 12, 7, 10, 0, tzinfo=IST).isoformat(),
            "end": datetime(2026, 12, 7, 11, 0, tzinfo=IST).isoformat(),
        },
    )
    assert first.status_code == 201

    second = client.post(
        "/bookings",
        json={
            "room_id": room_id,
            "creator_id": user_id,
            "attendee_ids": [],
            "title": "Slot Two",
            "start": datetime(2026, 12, 7, 11, 0, tzinfo=IST).isoformat(),
            "end": datetime(2026, 12, 7, 12, 0, tzinfo=IST).isoformat(),
        },
    )
    assert second.status_code == 201

def test_overlapping_booking_returns_409(client):
    users_res = client.get("/users")
    assert users_res.status_code == 200
    creator_id = users_res.json()[0]["id"]

    room_res = client.post("/rooms", json={"name": "Lock Test Room", "capacity": 6})
    assert room_res.status_code in (200, 201)
    room_id = room_res.json()["id"]

    first = client.post(
        "/bookings",
        json={
            "room_id": room_id,
            "creator_id": creator_id,
            "attendee_ids": [],
            "title": "Initial Booking",
            "start": datetime(2026, 12, 10, 14, 0, tzinfo=IST).isoformat(),
            "end": datetime(2026, 12, 10, 15, 0, tzinfo=IST).isoformat(),
        },
    )
    assert first.status_code == 201

    conflict = client.post(
        "/bookings",
        json={
            "room_id": room_id,
            "creator_id": creator_id,
            "attendee_ids": [],
            "title": "Overlapping Booking",
            "start": datetime(2026, 12, 10, 14, 30, tzinfo=IST).isoformat(),
            "end": datetime(2026, 12, 10, 15, 30, tzinfo=IST).isoformat(),
        },
    )
    assert conflict.status_code == 409