"""Seed the database with Indian tech venues, sample events, and an optional admin user.

Run from the backend/ directory after applying migrations:
    uv run python -m database.seed
    uv run python -m database.seed --admin-email admin@example.com --admin-name "Team Admin"

The admin password is read from the SEED_ADMIN_PASSWORD environment variable, or
asked for at the prompt, so it never ends up in the shell history. Seeding is safe
to run more than once: rows that already exist are left as they are.
"""

from __future__ import annotations

import argparse
import getpass
import os
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from core.security import hash_password
from database.session import session_scope
from database.types import utc_now
from models import Event, EventTicketType, User, UserRole, Venue
from observability.logger import get_logger

logger = get_logger("database.seed")

MIN_ADMIN_PASSWORD_LENGTH = 8

SEED_VENUES: list[dict[str, Any]] = [
    {
        "name": "Chennai Trade Centre",
        "location": "Mount Poonamallee Rd, Nandambakkam, Chennai, Tamil Nadu",
        "capacity": 1500,
        "amenities": ["Wi-Fi", "Projector", "Stage", "Parking", "Power backup", "Food court"],
        "hourly_rate": 60000.0,
        "latitude": 13.018261,
        "longitude": 80.186815,
    },
    {
        "name": "IIT Madras Research Park Auditorium",
        "location": "Kanagam Rd, Taramani, Chennai, Tamil Nadu",
        "capacity": 450,
        "amenities": ["Wi-Fi", "Projector", "Breakout rooms", "Parking", "Power backup"],
        "hourly_rate": 18000.0,
        "latitude": 12.989643,
        "longitude": 80.242072,
    },
    {
        "name": "CODISSIA Trade Fair Complex",
        "location": "Avinashi Rd, Coimbatore, Tamil Nadu",
        "capacity": 1200,
        "amenities": ["Wi-Fi", "Projector", "Stage", "Parking", "Power backup"],
        "hourly_rate": 40000.0,
        "latitude": 11.002635,
        "longitude": 76.96848,
    },
    {
        "name": "Infosys Convention Centre",
        "location": "Electronics City Phase 1, Bengaluru, Karnataka",
        "capacity": 900,
        "amenities": ["Wi-Fi", "Projector", "Breakout rooms", "Parking", "Cafeteria"],
        "hourly_rate": 45000.0,
        "latitude": 12.840173,
        "longitude": 77.65951,
    },
    {
        "name": "NIMHANS Convention Centre",
        "location": "Hosur Rd, Bengaluru, Karnataka",
        "capacity": 750,
        "amenities": ["Wi-Fi", "Projector", "Stage", "Parking", "Power backup"],
        "hourly_rate": 35000.0,
        "latitude": 12.9139,
        "longitude": 77.624615,
    },
    {
        "name": "Infosys Mysuru Campus Auditorium",
        "location": "Hebbal Industrial Area, Mysuru, Karnataka",
        "capacity": 600,
        "amenities": ["Wi-Fi", "Projector", "Breakout rooms", "Parking", "Cafeteria"],
        "hourly_rate": 25000.0,
        "latitude": 12.304146,
        "longitude": 76.652952,
    },
    {
        "name": "HITEX Exhibition Centre",
        "location": "Izzat Nagar, Hyderabad, Telangana",
        "capacity": 2000,
        "amenities": ["Wi-Fi", "Projector", "Stage", "Parking", "Power backup", "Food court"],
        "hourly_rate": 75000.0,
        "latitude": 17.470811,
        "longitude": 78.374915,
    },
    {
        "name": "T-Hub Innovation Hall",
        "location": "Knowledge City, Raidurg, Hyderabad, Telangana",
        "capacity": 400,
        "amenities": ["Wi-Fi", "Projector", "Breakout rooms", "Power backup", "Cafeteria"],
        "hourly_rate": 20000.0,
        "latitude": 17.360589,
        "longitude": 78.474061,
    },
    {
        "name": "MCCIA Trade Tower Hall",
        "location": "Senapati Bapat Rd, Pune, Maharashtra",
        "capacity": 350,
        "amenities": ["Wi-Fi", "Projector", "Parking", "Power backup"],
        "hourly_rate": 15000.0,
        "latitude": 18.524179,
        "longitude": 73.829666,
    },
    {
        "name": "Nehru Centre Hall",
        "location": "Dr Annie Besant Rd, Worli, Mumbai, Maharashtra",
        "capacity": 700,
        "amenities": ["Wi-Fi", "Projector", "Stage", "Parking", "Power backup"],
        "hourly_rate": 50000.0,
        "latitude": 19.010551,
        "longitude": 72.820377,
    },
    {
        "name": "Kerala Startup Mission Innovation Zone",
        "location": "Kinfra Hi-Tech Park, Kalamassery, Kochi, Kerala",
        "capacity": 300,
        "amenities": ["Wi-Fi", "Projector", "Breakout rooms", "Power backup", "Maker lab"],
        "hourly_rate": 12000.0,
        "latitude": 9.967903,
        "longitude": 76.244438,
    },
    {
        "name": "Technopark Park Centre Auditorium",
        "location": "Technopark Campus, Kazhakkoottam, Thiruvananthapuram, Kerala",
        "capacity": 500,
        "amenities": ["Wi-Fi", "Projector", "Breakout rooms", "Parking", "Power backup"],
        "hourly_rate": 16000.0,
        "latitude": 8.488227,
        "longitude": 76.947551,
    },
    {
        "name": "India Habitat Centre",
        "location": "Lodhi Rd, Delhi, Delhi",
        "capacity": 500,
        "amenities": ["Wi-Fi", "Projector", "Stage", "Parking", "Power backup"],
        "hourly_rate": 40000.0,
        "latitude": 28.589739,
        "longitude": 77.22501,
    },
    {
        "name": "Biswa Bangla Convention Centre",
        "location": "Action Area II, New Town, Kolkata, West Bengal",
        "capacity": 1500,
        "amenities": ["Wi-Fi", "Projector", "Stage", "Breakout rooms", "Parking", "Power backup"],
        "hourly_rate": 55000.0,
        "latitude": 22.612908,
        "longitude": 88.466554,
    },
    {
        "name": "Gujarat University Convention Centre",
        "location": "132 Feet Ring Rd, Memnagar, Ahmedabad, Gujarat",
        "capacity": 1000,
        "amenities": ["Wi-Fi", "Projector", "Stage", "Parking", "Power backup"],
        "hourly_rate": 30000.0,
        "latitude": 23.021537,
        "longitude": 72.580057,
    },
]

# Sample events are placed a few days after the seed date so they are always upcoming.
# Hours are in UTC: 4 is 9:30 am in India and 12 is 5:30 pm. An event with "days_long"
# ends that many days after it starts, at "end_hour". Their pictures are in the project's
# Cloudflare R2 bucket, under seed/events/. The same files are in
# frontend/public/images/events, where they were uploaded from.
SEED_IMAGE_BASE_URL = "https://pub-e0b2bcebe8fc44cfb37623306f130216.r2.dev/seed/events"

SEED_EVENTS: list[dict[str, Any]] = [
    {
        "title": "GenAI Build Night",
        "description": (
            "An evening of building with large language models. Bring a laptop, pick a "
            "problem statement, and demo a working agent or RAG app before the night ends. "
            "Mentors from Bengaluru's AI community will be around to help."
        ),
        "venue_name": "NIMHANS Convention Centre",
        "days_from_now": 3,
        "start_hour": 11,
        "end_hour": 16,
        "capacity": 400,
        "category": "ai-ml",
        "organizer": "Bengaluru AI Collective",
        "image_url": f"{SEED_IMAGE_BASE_URL}/genai-night.webp",
    },
    {
        "title": "Protothon — National Prototyping Challenge",
        "description": (
            "A 36-hour hackathon where student and professional teams turn an idea into a "
            "working prototype. Tracks cover fintech, healthtech, and sustainability, with "
            "mentoring rounds through the night and a final demo to an industry jury."
        ),
        "venue_name": "Infosys Convention Centre",
        "days_from_now": 5,
        "days_long": 2,
        "start_hour": 4,
        "end_hour": 12,
        "capacity": 600,
        "category": "hackathon",
        "organizer": "Infosys Springboard",
        "image_url": f"{SEED_IMAGE_BASE_URL}/prototyping.webp",
    },
    {
        "title": "Operation Blackout — Cybersecurity Sprint",
        "description": (
            "A capture-the-flag sprint on web exploitation, forensics, cryptography, and "
            "reverse engineering. Teams of up to four defend their own services while "
            "attacking others on a live scoreboard."
        ),
        "venue_name": "T-Hub Innovation Hall",
        "days_from_now": 7,
        "start_hour": 4,
        "end_hour": 13,
        "capacity": 250,
        "category": "competition",
        "organizer": "Hyderabad Security Guild",
        "image_url": f"{SEED_IMAGE_BASE_URL}/cybersecurity.webp",
    },
    {
        "title": "CodeClash — Competitive Programming Finals",
        "description": (
            "The on-site finals of the CodeClash series. The top teams from the online "
            "rounds solve ten algorithmic problems in five hours, ICPC style, with a "
            "frozen scoreboard for the last hour."
        ),
        "venue_name": "IIT Madras Research Park Auditorium",
        "days_from_now": 9,
        "start_hour": 4,
        "end_hour": 11,
        "capacity": 300,
        "category": "competition",
        "organizer": "IIT Madras Programming Club",
        "image_url": f"{SEED_IMAGE_BASE_URL}/coding-contest.webp",
    },
    {
        "title": "On-Device AI for Mobile Workshop",
        "description": (
            "A hands-on workshop on running models on phones: quantisation, TensorFlow "
            "Lite, and Core ML. You will leave with an Android or iOS app that classifies "
            "images without a network connection."
        ),
        "venue_name": "MCCIA Trade Tower Hall",
        "days_from_now": 11,
        "start_hour": 5,
        "end_hour": 11,
        "capacity": 120,
        "category": "workshop",
        "organizer": "Pune Mobile Developers",
        "image_url": f"{SEED_IMAGE_BASE_URL}/mobile-ai.webp",
    },
    {
        "title": "Campus Ideathon",
        "description": (
            "Students pitch ideas that solve a problem on their own campus, from mess "
            "food waste to lab booking. No code is needed: teams work on the problem, the "
            "user, and a one-page plan, then present to faculty and alumni mentors."
        ),
        "venue_name": "Infosys Mysuru Campus Auditorium",
        "days_from_now": 13,
        "start_hour": 4,
        "end_hour": 12,
        "capacity": 450,
        "category": "ideathon",
        "organizer": "Mysuru Student Innovation Cell",
        "image_url": f"{SEED_IMAGE_BASE_URL}/ideathon.webp",
    },
    {
        "title": "HackAnywhere — Hybrid Hackathon",
        "description": (
            "A weekend hackathon for distributed teams. Join from the Kochi hub or from "
            "home: everything from team formation to judging runs online, and the hub "
            "stays open through the night for those who want to build together."
        ),
        "venue_name": "Kerala Startup Mission Innovation Zone",
        "days_from_now": 15,
        "days_long": 2,
        "start_hour": 4,
        "end_hour": 11,
        "capacity": 200,
        "category": "hackathon",
        "organizer": "Kerala Startup Mission",
        "image_url": f"{SEED_IMAGE_BASE_URL}/remote-hackathon.webp",
    },
    {
        "title": "Founders Pitch Day",
        "description": (
            "Twenty early-stage startups get five minutes each in front of a panel of "
            "founders and investors. Come to pitch, to give feedback, or to meet people "
            "building in Mumbai. Register as a founder or as an attendee."
        ),
        "venue_name": "Nehru Centre Hall",
        "days_from_now": 17,
        "start_hour": 5,
        "end_hour": 12,
        "capacity": 300,
        "category": "competition",
        "organizer": "Mumbai Founders Circle",
        "image_url": f"{SEED_IMAGE_BASE_URL}/pitch.webp",
    },
    {
        "title": "Open Source Contribution Weekend",
        "description": (
            "Two days of guided open source work. Maintainers walk first-time contributors "
            "through setting up a project, picking a good first issue, and opening a pull "
            "request that gets merged."
        ),
        "venue_name": "Technopark Park Centre Auditorium",
        "days_from_now": 19,
        "days_long": 2,
        "start_hour": 4,
        "end_hour": 11,
        "capacity": 250,
        "category": "workshop",
        "organizer": "FOSS Kerala",
        "image_url": f"{SEED_IMAGE_BASE_URL}/open-source.webp",
    },
    {
        "title": "Makers Hardware Hackathon",
        "description": (
            "Build something you can hold. Teams get microcontrollers, sensors, 3D "
            "printers, and a soldering bench for 30 hours to make a working device for "
            "agriculture, textiles, or manufacturing."
        ),
        "venue_name": "CODISSIA Trade Fair Complex",
        "days_from_now": 21,
        "days_long": 2,
        "start_hour": 4,
        "end_hour": 10,
        "capacity": 500,
        "category": "hackathon",
        "organizer": "Coimbatore Makers Forum",
        "image_url": f"{SEED_IMAGE_BASE_URL}/maker.webp",
    },
    {
        "title": "Data Science Bootcamp",
        "description": (
            "A full-day bootcamp that goes from a raw dataset to a deployed model: data "
            "cleaning with pandas, feature engineering, gradient boosting, and model "
            "evaluation. Basic Python is all you need."
        ),
        "venue_name": "India Habitat Centre",
        "days_from_now": 23,
        "start_hour": 4,
        "end_hour": 12,
        "capacity": 200,
        "category": "ai-ml",
        "organizer": "Delhi Data Science Meetup",
        "image_url": f"{SEED_IMAGE_BASE_URL}/data-science.webp",
    },
    {
        "title": "RoboRumble Robotics Challenge",
        "description": (
            "Line followers, maze solvers, and robot sumo in one arena. School and college "
            "teams bring their own robots and compete in knockout rounds through the day."
        ),
        "venue_name": "Chennai Trade Centre",
        "days_from_now": 25,
        "start_hour": 4,
        "end_hour": 12,
        "capacity": 800,
        "category": "competition",
        "organizer": "Chennai Robotics Society",
        "image_url": f"{SEED_IMAGE_BASE_URL}/robotics.webp",
    },
    {
        "title": "Civic Tech Hackathon",
        "description": (
            "Work with open government data to build tools for the city: flood alerts, bus "
            "tracking, and ward-level grievance maps. Officials from the municipal "
            "corporation join the mentoring and the final review."
        ),
        "venue_name": "Biswa Bangla Convention Centre",
        "days_from_now": 27,
        "days_long": 2,
        "start_hour": 4,
        "end_hour": 11,
        "capacity": 600,
        "category": "hackathon",
        "organizer": "Kolkata Civic Tech Network",
        "image_url": f"{SEED_IMAGE_BASE_URL}/civic-tech.webp",
    },
    {
        "title": "Cloud Native Day",
        "description": (
            "A one-day conference on Kubernetes, platform engineering, and observability, "
            "with talks from teams that run large systems in production and an afternoon "
            "of hands-on labs."
        ),
        "venue_name": "HITEX Exhibition Centre",
        "days_from_now": 29,
        "start_hour": 4,
        "end_hour": 12,
        "capacity": 1200,
        "category": "conference",
        "organizer": "Cloud Native Hyderabad",
        "image_url": f"{SEED_IMAGE_BASE_URL}/cloud.webp",
    },
    {
        "title": "Design Jam",
        "description": (
            "Designers and developers team up for a day of rapid design. Each team gets a "
            "brief in the morning, tests paper prototypes with real users by lunch, and "
            "shows a clickable prototype in the evening."
        ),
        "venue_name": "Gujarat University Convention Centre",
        "days_from_now": 31,
        "start_hour": 4,
        "end_hour": 12,
        "capacity": 300,
        "category": "ideathon",
        "organizer": "Ahmedabad Design Community",
        "image_url": f"{SEED_IMAGE_BASE_URL}/design-jam.webp",
    },
    {
        "title": "AI Builders Summit",
        "description": (
            "A full-day conference on building with AI: agentic workflows, RAG "
            "architectures, evaluation, and running models in production. Two tracks of "
            "talks and a demo floor of projects from across India."
        ),
        "venue_name": "Infosys Convention Centre",
        "days_from_now": 34,
        "start_hour": 4,
        "end_hour": 12,
        "capacity": 850,
        "category": "conference",
        "organizer": "AI Builders India",
        "image_url": f"{SEED_IMAGE_BASE_URL}/conference.webp",
    },
    {
        "title": "Namma Hack — 24-Hour Hackathon",
        "description": (
            "Bengaluru's overnight hackathon. Form a team of up to four, pick an open "
            "problem statement on mobility, energy, or local language tech, and ship a "
            "demo in 24 hours."
        ),
        "venue_name": "NIMHANS Convention Centre",
        "days_from_now": 37,
        "days_long": 2,
        "start_hour": 5,
        "end_hour": 6,
        "capacity": 500,
        "category": "hackathon",
        "organizer": "Bengaluru Hack Club",
        "image_url": f"{SEED_IMAGE_BASE_URL}/hackathon-hall.webp",
    },
    {
        "title": "Student Innovation Awards",
        "description": (
            "The season finale. The best projects from this season's hackathons and "
            "ideathons present on stage, and a jury picks the winners in each category. "
            "Open to everyone who wants to watch."
        ),
        "venue_name": "Chennai Trade Centre",
        "days_from_now": 41,
        "start_hour": 9,
        "end_hour": 14,
        "capacity": 1000,
        "category": "competition",
        "organizer": "Tamil Nadu Student Tech Council",
        "image_url": f"{SEED_IMAGE_BASE_URL}/awards.webp",
    },
]


# Ticket types for some of the sample events, by event title, so the site shows both
# free events and events with priced tickets. Prices are whole rupees. The same list
# is added to existing databases by migration a3f9c1d2e8b4.
SEED_TICKET_TYPES: dict[str, list[dict[str, Any]]] = {
    "AI Builders Summit": [
        {"name": "Student", "price": 499, "seats": 300, "description": "Show a valid student ID at check-in."},
        {"name": "Delegate", "price": 1499, "seats": None, "description": "All talks and the expo floor."},
        {"name": "VIP", "price": 4999, "seats": 50, "description": "Front-row seat and lunch with the speakers."},
    ],
    "Cloud Native Day": [
        {"name": "Early bird", "price": 799, "seats": 200, "description": "Same access as Standard, for the first 200."},
        {"name": "Standard", "price": 1199, "seats": None, "description": "All talks and hands-on labs."},
    ],
    "Data Science Bootcamp": [
        {"name": "Student", "price": 399, "seats": 80, "description": "Show a valid student ID at check-in."},
        {"name": "Professional", "price": 999, "seats": None, "description": "Course material and a certificate."},
    ],
    "On-Device AI for Mobile Workshop": [
        {"name": "Workshop pass", "price": 599, "seats": None, "description": "Lab seat with a test phone."},
    ],
    "Founders Pitch Day": [
        {"name": "Audience", "price": 0, "seats": None, "description": "Watch the pitches and network."},
        {"name": "Startup pitch slot", "price": 2000, "seats": 20, "description": "One five-minute pitch for a startup team."},
    ],
    "Makers Hardware Hackathon": [
        {"name": "Participant", "price": 0, "seats": None, "description": "Bring your own parts and tools."},
        {"name": "Participant with kit", "price": 1500, "seats": 100, "description": "Includes a starter kit you keep."},
    ],
}


@dataclass(frozen=True)
class SeedSummary:
    """How many rows one seeding run added."""

    venues_created: int
    events_created: int
    admin_created: bool


def seed_venues(session: Session) -> int:
    """Insert the starter venues that are not in the database yet. Returns how many were added."""
    existing_names = set(session.scalars(select(Venue.name)).all())
    new_venues = [Venue(**data) for data in SEED_VENUES if data["name"] not in existing_names]
    session.add_all(new_venues)
    session.flush()
    return len(new_venues)


def seed_events(session: Session, now: datetime | None = None) -> int:
    """Insert the sample events, but only into an empty events table. Returns how many were added."""
    if session.scalar(select(func.count()).select_from(Event)):
        return 0

    today = (now or utc_now()).replace(minute=0, second=0, microsecond=0)
    venue_ids = dict(session.execute(select(Venue.name, Venue.id)).all())
    created = 0
    for data in SEED_EVENTS:
        venue_id = venue_ids.get(data["venue_name"])
        if venue_id is None:
            logger.warning("Skipping '%s': venue '%s' not found", data["title"], data["venue_name"])
            continue
        day = today + timedelta(days=data["days_from_now"])
        last_day = day + timedelta(days=data.get("days_long", 1) - 1)
        session.add(
            Event(
                title=data["title"],
                description=data["description"],
                venue_id=venue_id,
                start_time=day.replace(hour=data["start_hour"]),
                end_time=last_day.replace(hour=data["end_hour"]),
                capacity=data["capacity"],
                category=data["category"],
                organizer=data["organizer"],
                image_url=data.get("image_url"),
                ticket_types=[
                    EventTicketType(**ticket) for ticket in SEED_TICKET_TYPES.get(data["title"], [])
                ],
            )
        )
        created += 1
    session.flush()
    return created


def seed_admin(session: Session, email: str, password: str, name: str = "Admin") -> bool:
    """Create an ADMIN user unless that email is already registered. Returns True if created.

    An existing account is never changed, so re-running the seed cannot reset a password.
    """
    if len(password) < MIN_ADMIN_PASSWORD_LENGTH:
        raise ValueError(
            f"Admin password must be at least {MIN_ADMIN_PASSWORD_LENGTH} characters long."
        )
    normalized_email = email.strip().lower()
    if session.scalar(select(User.id).where(User.email == normalized_email)) is not None:
        return False

    session.add(
        User(
            name=name.strip(),
            email=normalized_email,
            password_hash=hash_password(password),
            role=UserRole.ADMIN.value,
        )
    )
    session.flush()
    return True


def seed_database(
    session: Session,
    admin_email: str | None = None,
    admin_password: str | None = None,
    admin_name: str = "Admin",
    now: datetime | None = None,
) -> SeedSummary:
    """Seed venues, sample events, and (when an email is given) an admin user."""
    if admin_email and not admin_password:
        raise ValueError("An admin password is required when an admin email is given.")

    venues_created = seed_venues(session)
    events_created = seed_events(session, now=now)
    admin_created = False
    if admin_email and admin_password:
        admin_created = seed_admin(session, admin_email, admin_password, admin_name)
    return SeedSummary(venues_created, events_created, admin_created)


def main() -> None:
    """Command-line entry point: ``uv run python -m database.seed``."""
    parser = argparse.ArgumentParser(description="Seed the event management database.")
    parser.add_argument("--admin-email", help="Create an ADMIN user with this email.")
    parser.add_argument("--admin-name", default="Admin", help="Display name for the admin user.")
    args = parser.parse_args()

    admin_password: str | None = None
    if args.admin_email:
        admin_password = os.getenv("SEED_ADMIN_PASSWORD") or getpass.getpass("Admin password: ")

    with session_scope() as session:
        summary = seed_database(
            session,
            admin_email=args.admin_email,
            admin_password=admin_password,
            admin_name=args.admin_name,
        )
    logger.info(
        "Seed complete: %d venues, %d events, admin created: %s",
        summary.venues_created,
        summary.events_created,
        summary.admin_created,
    )


if __name__ == "__main__":
    main()
