"""Ticket types: a host gives an event several tickets with prices; attendees pick one."""

from __future__ import annotations

from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from models import Event, EventTicketType, User, UserRole, Venue
from schemas.event import EventUpdate, TicketTypeInput
from services.event_service import update_event
from services.exceptions import ConflictError, InvalidInputError
from services.registration_service import register_user_for_event
from tests.factories import DEFAULT_EVENT_START, auth_headers, make_event, make_user, make_venue


@pytest.fixture()
def admin(db_session: Session) -> User:
    user = make_user(db_session, name="Host", email="host@example.com", role=UserRole.ADMIN.value)
    db_session.commit()
    return user


@pytest.fixture()
def venue(db_session: Session) -> Venue:
    hall = make_venue(db_session)
    db_session.commit()
    return hall


def _attendee(db_session: Session, name: str) -> User:
    user = make_user(db_session, name=name, email=f"{name.lower()}@example.com")
    db_session.commit()
    return user


def _event_with_tickets(db_session: Session, venue: Venue, capacity: int = 40) -> Event:
    event = make_event(db_session, venue, capacity=capacity)
    event.ticket_types = [
        EventTicketType(name="Standard", price=0),
        EventTicketType(name="VIP", price=999, seats=1, description="Front row"),
    ]
    db_session.commit()
    return event


def _ticket(event: Event, name: str) -> EventTicketType:
    return next(ticket for ticket in event.ticket_types if ticket.name == name)


def _event_body(venue: Venue, **overrides: Any) -> dict[str, Any]:
    body: dict[str, Any] = {
        "title": "Design Summit",
        "venue_id": venue.id,
        "start_time": DEFAULT_EVENT_START.isoformat(),
        "end_time": DEFAULT_EVENT_START.replace(hour=18).isoformat(),
        "capacity": 50,
    }
    body.update(overrides)
    return body


# --- Creating and changing ticket types through the API -------------------------------


def test_host_creates_an_event_with_ticket_types(
    client: TestClient, admin: User, venue: Venue
) -> None:
    response = client.post(
        "/api/events",
        json=_event_body(
            venue,
            ticket_types=[
                {"name": " VIP ", "price": 1499, "seats": 10, "description": "Lunch included"},
                {"name": "Student", "price": 199},
            ],
        ),
        headers=auth_headers(admin),
    )

    assert response.status_code == 201
    tickets = response.json()["ticket_types"]
    # Cheapest first.
    assert [(t["name"], t["price"], t["seats"]) for t in tickets] == [
        ("Student", 199, None),
        ("VIP", 1499, 10),
    ]
    assert tickets[1]["description"] == "Lunch included"
    assert tickets[1]["seats_left"] == 10
    assert tickets[0]["seats_left"] == 50

    shown = client.get(f"/api/events/{response.json()['id']}").json()
    assert [t["name"] for t in shown["ticket_types"]] == ["Student", "VIP"]


def test_an_event_without_ticket_types_lists_none(
    client: TestClient, admin: User, venue: Venue
) -> None:
    response = client.post("/api/events", json=_event_body(venue), headers=auth_headers(admin))

    assert response.status_code == 201
    assert response.json()["ticket_types"] == []


@pytest.mark.parametrize(
    ("ticket_types", "message"),
    [
        ([{"name": "VIP"}, {"name": "vip"}], "share the name"),
        ([{"name": "  "}], "must not be blank"),
        ([{"name": "VIP", "price": -1}], "greater than or equal to 0"),
        ([{"name": "VIP", "seats": 0}], "greater than or equal to 1"),
        ([{"name": f"T{n}"} for n in range(11)], "at most 10"),
        ([{"id": 4, "name": "VIP"}], "cannot have an id"),
    ],
)
def test_bad_ticket_types_are_refused(
    client: TestClient, admin: User, venue: Venue, ticket_types: list[dict[str, Any]], message: str
) -> None:
    response = client.post(
        "/api/events", json=_event_body(venue, ticket_types=ticket_types), headers=auth_headers(admin)
    )

    assert response.status_code == 422
    assert message in str(response.json())


def test_a_ticket_type_cannot_keep_more_seats_than_the_event(
    client: TestClient, admin: User, venue: Venue
) -> None:
    response = client.post(
        "/api/events",
        json=_event_body(venue, capacity=20, ticket_types=[{"name": "VIP", "seats": 21}]),
        headers=auth_headers(admin),
    )

    assert response.status_code == 400
    assert "has 21 seats, but the event has only 20" in response.json()["detail"]


def test_host_adds_changes_and_removes_ticket_types_later(
    client: TestClient, admin: User, venue: Venue, db_session: Session
) -> None:
    event = _event_with_tickets(db_session, venue)
    standard = _ticket(event, "Standard")

    response = client.put(
        f"/api/events/{event.id}",
        json={
            "ticket_types": [
                {"id": standard.id, "name": "General", "price": 99},
                {"name": "Student", "price": 49, "seats": 5},
            ]
        },
        headers=auth_headers(admin),
    )

    assert response.status_code == 200
    tickets = response.json()["ticket_types"]
    assert [(t["name"], t["price"]) for t in tickets] == [("Student", 49), ("General", 99)]
    assert next(t for t in tickets if t["name"] == "General")["id"] == standard.id


def test_changing_other_fields_keeps_the_ticket_types(
    client: TestClient, admin: User, venue: Venue, db_session: Session
) -> None:
    event = _event_with_tickets(db_session, venue)

    response = client.put(
        f"/api/events/{event.id}", json={"title": "Renamed"}, headers=auth_headers(admin)
    )

    assert response.status_code == 200
    assert [t["name"] for t in response.json()["ticket_types"]] == ["Standard", "VIP"]


def test_attendees_cannot_change_ticket_types(
    client: TestClient, venue: Venue, db_session: Session
) -> None:
    event = _event_with_tickets(db_session, venue)
    attendee = _attendee(db_session, "Alice")

    response = client.put(
        f"/api/events/{event.id}", json={"ticket_types": []}, headers=auth_headers(attendee)
    )

    assert response.status_code == 403


# --- Rules for changing ticket types that people hold ---------------------------------


def test_a_ticket_type_people_hold_cannot_be_removed(db_session: Session, venue: Venue) -> None:
    event = _event_with_tickets(db_session, venue)
    vip = _ticket(event, "VIP")
    register_user_for_event(db_session, _attendee(db_session, "Alice"), event.id, ticket_type="VIP")
    standard = _ticket(event, "Standard")

    with pytest.raises(ConflictError, match="'VIP' cannot be removed; 1 people hold it"):
        update_event(
            db_session,
            event.id,
            EventUpdate(ticket_types=[TicketTypeInput(id=standard.id, name="Standard")]),
        )
    db_session.refresh(event)
    assert {ticket.id for ticket in event.ticket_types} == {standard.id, vip.id}


def test_a_ticket_type_cannot_drop_below_the_people_holding_it(
    db_session: Session, venue: Venue
) -> None:
    event = _event_with_tickets(db_session, venue)
    standard = _ticket(event, "Standard")
    for name in ("Alice", "Bob"):
        register_user_for_event(db_session, _attendee(db_session, name), event.id, ticket_type="Standard")
    vip = _ticket(event, "VIP")

    with pytest.raises(ConflictError, match="cannot have 1 seats; 2 people already hold it"):
        update_event(
            db_session,
            event.id,
            EventUpdate(
                ticket_types=[
                    TicketTypeInput(id=standard.id, name="Standard", seats=1),
                    TicketTypeInput(id=vip.id, name="VIP", price=999, seats=1),
                ]
            ),
        )


def test_an_id_from_another_event_is_refused(db_session: Session, venue: Venue) -> None:
    event = _event_with_tickets(db_session, venue)
    other = make_event(
        db_session, make_venue(db_session, name="Second Hall"), title="Other", capacity=10
    )
    other.ticket_types = [EventTicketType(name="Other ticket", price=5)]
    db_session.commit()

    with pytest.raises(InvalidInputError, match="is not a ticket type of event"):
        update_event(
            db_session,
            event.id,
            EventUpdate(ticket_types=[TicketTypeInput(id=other.ticket_types[0].id, name="Mine")]),
        )


def test_lowering_capacity_below_a_ticket_types_seats_is_refused(
    db_session: Session, venue: Venue
) -> None:
    event = make_event(db_session, venue, capacity=40)
    event.ticket_types = [EventTicketType(name="VIP", price=500, seats=30)]
    db_session.commit()

    with pytest.raises(InvalidInputError, match="has 30 seats, but the event has only 20"):
        update_event(db_session, event.id, EventUpdate(capacity=20))


# --- Registering with a ticket type ---------------------------------------------------


def test_attendee_picks_a_ticket_type_and_keeps_its_price(
    client: TestClient, venue: Venue, db_session: Session
) -> None:
    event = _event_with_tickets(db_session, venue)
    vip = _ticket(event, "VIP")
    alice = _attendee(db_session, "Alice")

    response = client.post(
        f"/api/events/{event.id}/register",
        json={"ticket_type_id": vip.id},
        headers=auth_headers(alice),
    )

    assert response.status_code == 201
    body = response.json()
    assert (body["ticket_type"], body["ticket_type_id"], body["ticket_price"]) == ("VIP", vip.id, 999)

    # A later price change does not rewrite the registration.
    vip.price = 1999
    db_session.commit()
    mine = client.get("/api/registrations/me", headers=auth_headers(alice)).json()
    assert mine[0]["ticket_price"] == 999

    event_now = client.get(f"/api/events/{event.id}").json()
    vip_now = next(t for t in event_now["ticket_types"] if t["name"] == "VIP")
    assert (vip_now["registered"], vip_now["seats_left"]) == (1, 0)


def test_a_ticket_type_can_be_chosen_by_name(db_session: Session, venue: Venue) -> None:
    event = _event_with_tickets(db_session, venue)

    registration = register_user_for_event(
        db_session, _attendee(db_session, "Alice"), event.id, ticket_type="vip"
    )

    assert registration.ticket_type == "VIP"
    assert registration.ticket_price == 999


def test_several_ticket_types_need_a_choice(
    client: TestClient, venue: Venue, db_session: Session
) -> None:
    event = _event_with_tickets(db_session, venue)

    response = client.post(
        f"/api/events/{event.id}/register", headers=auth_headers(_attendee(db_session, "Alice"))
    )

    assert response.status_code == 400
    assert "Choose one of: Standard (free), VIP (₹999)" in response.json()["detail"]


def test_one_ticket_type_is_used_without_asking(db_session: Session, venue: Venue) -> None:
    event = make_event(db_session, venue)
    event.ticket_types = [EventTicketType(name="Delegate", price=2500)]
    db_session.commit()

    registration = register_user_for_event(db_session, _attendee(db_session, "Alice"), event.id)

    assert (registration.ticket_type, registration.ticket_price) == ("Delegate", 2500)


def test_an_unknown_ticket_type_is_refused(db_session: Session, venue: Venue) -> None:
    event = _event_with_tickets(db_session, venue)
    alice = _attendee(db_session, "Alice")

    with pytest.raises(InvalidInputError, match="Unknown ticket type 'Platinum'"):
        register_user_for_event(db_session, alice, event.id, ticket_type="Platinum")
    with pytest.raises(InvalidInputError, match="Unknown ticket type 999"):
        register_user_for_event(db_session, alice, event.id, ticket_type_id=999)


def test_a_sold_out_ticket_type_is_refused_while_others_stay_open(
    db_session: Session, venue: Venue
) -> None:
    event = _event_with_tickets(db_session, venue)
    register_user_for_event(db_session, _attendee(db_session, "Alice"), event.id, ticket_type="VIP")
    bob = _attendee(db_session, "Bob")

    with pytest.raises(ConflictError, match="'VIP' tickets for 'Python AI Workshop' are sold out"):
        register_user_for_event(db_session, bob, event.id, ticket_type="VIP")
    registration = register_user_for_event(db_session, bob, event.id, ticket_type="Standard")
    assert registration.ticket_type == "Standard"


def test_the_host_sees_which_ticket_each_person_holds(
    client: TestClient, admin: User, venue: Venue, db_session: Session
) -> None:
    event = _event_with_tickets(db_session, venue)
    register_user_for_event(db_session, _attendee(db_session, "Alice"), event.id, ticket_type="VIP")

    rows = client.get(f"/api/events/{event.id}/registrations", headers=auth_headers(admin)).json()

    assert [(row["ticket_type"], row["ticket_price"]) for row in rows] == [("VIP", 999)]
