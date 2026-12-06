from datetime import datetime
from zoneinfo import ZoneInfo

IST = ZoneInfo("Asia/Kolkata")


def _users_by_name(client):
    res = client.get("/users")
    assert res.status_code == 200
    return {u["name"]: u for u in res.json()}


def _rooms_by_name(client):
    res = client.get("/rooms")
    assert res.status_code == 200
    return {r["name"]: r for r in res.json()}


def test_suggest_intern_blocked_from_board_room(client):
    users = _users_by_name(client)
    rooms = _rooms_by_name(client)

    res = client.post(
        f"/rooms/{rooms['Board Room']['id']}/suggest",
        json={
            "requester_id": users["Divya"]["id"],
            "attendee_ids": [],
            "duration_minutes": 30,
            "date": "2026-12-08",
        },
    )
    assert res.status_code == 200
    assert res.json()["slots"] == []

def test_suggest_cleaning_buffer_for_over_60_minutes(client):
    users = _users_by_name(client)
    rooms = _rooms_by_name(client)
    room_id = rooms["Huddle"]["id"]

    created = client.post(
        "/bookings",
        json={
            "room_id": room_id,
            "creator_id": users["Chen"]["id"],
            "attendee_ids": [],
            "title": "Deep Dive",
            "start": datetime(2026, 12, 8, 9, 30, tzinfo=IST).isoformat(),
            "end": datetime(2026, 12, 8, 11, 0, tzinfo=IST).isoformat(),
        },
    )
    assert created.status_code == 201

    res = client.post(
        f"/rooms/{room_id}/suggest",
        json={
            "requester_id": users["Chen"]["id"],
            "attendee_ids": [],
            "duration_minutes": 30,
            "date": "2026-12-08",
        },
    )
    assert res.status_code == 200
    assert res.json()["slots"][0]["start"] == "2026-12-08T11:15:00+05:30"


def test_suggest_manager_allowed_in_board_room(client):
    users = _users_by_name(client)
    rooms = _rooms_by_name(client)

    res = client.post(
        f"/rooms/{rooms['Board Room']['id']}/suggest",
        json={
            "requester_id": users["Chen"]["id"],
            "attendee_ids": [],
            "duration_minutes": 45,
            "date": "2026-12-10",
        },
    )
    assert res.status_code == 200
    assert len(res.json()["slots"]) == 3
    assert res.json()["slots"][0]["start"] == "2026-12-10T09:30:00+05:30"


def test_suggest_lunch_rule_thirty_vs_forty_five_minutes(client):
    users = _users_by_name(client)
    rooms = _rooms_by_name(client)
    room_id = rooms["Board Room"]["id"]

    for idx, (start_h, end_h) in enumerate([(9, 10), (10, 11), (11, 12), (12, 13)]):
        res = client.post(
            "/bookings",
            json={
                "room_id": room_id,
                "creator_id": users["Chen"]["id"],
                "attendee_ids": [],
                "title": f"Morning Block {idx}",
                "start": datetime(2026, 12, 10, start_h, 0, tzinfo=IST).isoformat(),
                "end": datetime(2026, 12, 10, end_h, 0, tzinfo=IST).isoformat(),
            },
        )
        assert res.status_code == 201

    short_slot = client.post(
        f"/rooms/{room_id}/suggest",
        json={
            "requester_id": users["Chen"]["id"],
            "attendee_ids": [],
            "duration_minutes": 30,
            "date": "2026-12-10",
        },
    )
    assert short_slot.status_code == 200
    assert short_slot.json()["slots"][0]["start"] == "2026-12-10T13:00:00+05:30"

    longer_slot = client.post(
        f"/rooms/{room_id}/suggest",
        json={
            "requester_id": users["Chen"]["id"],
            "attendee_ids": [],
            "duration_minutes": 45,
            "date": "2026-12-10",
        },
    )
    assert longer_slot.status_code == 200
    assert longer_slot.json()["slots"][0]["start"] == "2026-12-10T14:00:00+05:30"