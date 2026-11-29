# 📋 API Specifications & Contracts

This document serves as the formal API contract for the **Smart Event Management Platform**, capturing both **currently implemented** endpoints and **planned RESTful v1** endpoints.

> [!NOTE]
> - Base URL (Development): `http://localhost:8000`
> - Data Format: `application/json`
> - Timezone Standard: All timestamps use UTC ISO-8601 formatting (`YYYY-MM-DDTHH:MM:SSZ`)

---

## Endpoint Status Overview

| Method | Endpoint | Category | Status |
| :--- | :--- | :--- | :---: |
| `GET` | `/health` | System Health | ✅ Implemented |
| `POST` | `/api/chat` | Conversational Agentic AI | ✅ Implemented |
| `GET` | `/api/v1/events` | Events Management | 🔄 Planned |
| `POST` | `/api/v1/events` | Events Management | 🔄 Planned |
| `GET` | `/api/v1/events/{id}` | Events Management | 🔄 Planned |
| `PATCH`| `/api/v1/events/{id}` | Events Management | 🔄 Planned |
| `DELETE`| `/api/v1/events/{id}` | Events Management | 🔄 Planned |
| `GET` | `/api/v1/venues` | Venue Management | 🔄 Planned |
| `GET` | `/api/v1/venues/{id}` | Venue Management | 🔄 Planned |
| `GET` | `/api/v1/venues/availability` | Venue Management | 🔄 Planned |
| `POST` | `/api/v1/registrations` | Participant Registration | 🔄 Planned |
| `GET` | `/api/v1/registrations/me` | Participant Registration | 🔄 Planned |
| `DELETE`| `/api/v1/registrations/{id}`| Participant Registration | 🔄 Planned |
| `POST` | `/api/v1/auth/register` | Authentication | 🔄 Planned |
| `POST` | `/api/v1/auth/login` | Authentication | 🔄 Planned |
| `GET` | `/api/v1/auth/me` | Authentication | 🔄 Planned |

---

## 1. Implemented Endpoints

### 1.1 Service Health Check

Verify service readiness and database connectivity.

- **Method**: `GET`
- **Path**: `/health`
- **Authentication**: None

#### Response (`200 OK`)
```json
{
  "status": "ok",
  "database": "ready",
  "timestamp": "2026-11-30T01:00:00Z"
}
```

#### Error Response (`503 Service Unavailable`)
```json
{
  "detail": "Database unavailable: database is locked"
}
```

---

### 1.2 Conversational Agent Turn

Dispatches a natural-language prompt to the LangGraph multi-agent execution pipeline with memory preservation.

- **Method**: `POST`
- **Path**: `/api/chat`
- **Authentication**: None (Session-keyed)

#### Request Body (`ChatRequest`)
```json
{
  "message": "Book the Grand Ballroom on 2026-12-20 from 10:00 to 18:00 for the Annual AI Summit",
  "session_id": "session-user-42"
}
```

| Parameter | Type | Required | Constraints | Description |
| :--- | :--- | :---: | :--- | :--- |
| `message` | `string` | **Yes** | 1–4000 characters, non-blank | The natural-language user query or instruction |
| `session_id` | `string` | No | Max 128 characters | Unique identifier to retain conversational memory across turns |

#### Response Body (`ChatResponse`) (`200 OK`)
```json
{
  "session_id": "session-user-42",
  "response": {
    "answer": "The Grand Ballroom has been successfully booked for the Annual AI Summit on 2026-12-20 from 10:00Z to 18:00Z.",
    "intent": "event_management",
    "actions_taken": [
      "check_venue_availability",
      "create_event"
    ],
    "data": {
      "event": {
        "id": 4,
        "title": "Annual AI Summit",
        "description": "",
        "venue_id": 1,
        "venue_name": "Grand Ballroom",
        "venue_location": "Building A, Level 1",
        "start_time": "2026-12-20T10:00:00Z",
        "end_time": "2026-12-20T18:00:00Z",
        "capacity": 250,
        "status": "scheduled",
        "category": "conference",
        "organizer": "Event Team",
        "confirmed_registrations": 0,
        "available_seats": 250,
        "created_at": "2026-11-30T01:00:00Z",
        "updated_at": "2026-11-30T01:00:00Z"
      }
    },
    "sources": [],
    "follow_up_questions": [
      "Would you like to register speakers or attendees for this event?",
      "Do you need to review the AV and catering guidelines for the Grand Ballroom?"
    ]
  },
  "execution_logs": [
    {
      "node": "agent",
      "status": "completed",
      "duration_ms": 1105.3,
      "tool_calls": ["check_venue_availability"]
    },
    {
      "node": "tools",
      "tool": "check_venue_availability",
      "success": true,
      "duration_ms": 14.2
    },
    {
      "node": "agent",
      "status": "completed",
      "duration_ms": 950.1,
      "tool_calls": ["create_event"]
    },
    {
      "node": "tools",
      "tool": "create_event",
      "success": true,
      "duration_ms": 28.5
    },
    {
      "node": "format_output",
      "status": "completed",
      "duration_ms": 412.0
    }
  ],
  "timestamp": "2026-11-30T01:00:05Z"
}
```

#### Validation Error (`422 Unprocessable Entity`)
```json
{
  "error": "Validation error",
  "details": [
    {
      "type": "string_too_short",
      "loc": ["body", "message"],
      "msg": "String should have at least 1 characters",
      "input": ""
    }
  ],
  "timestamp": "2026-11-30T01:00:00Z"
}
```

---

## 2. Planned RESTful Endpoints (`/api/v1/`)

These direct REST endpoints will complement the conversational `/api/chat` agent in Phase 2 & 3.

### 2.1 Events Resource

#### `GET /api/v1/events`
Query upcoming and past events with query parameters.
- **Query Params**: `query` (str), `category` (str), `status` (scheduled|cancelled|completed), `venue_id` (int), `limit` (int)

**Response (`200 OK`):**
```json
{
  "count": 1,
  "events": [
    {
      "id": 1,
      "title": "Annual AI Builders Summit",
      "description": "Full-day conference covering agentic workflows.",
      "venue_id": 1,
      "venue_name": "Grand Ballroom",
      "start_time": "2026-12-03T09:00:00Z",
      "end_time": "2026-12-03T17:00:00Z",
      "capacity": 250,
      "status": "scheduled",
      "confirmed_registrations": 45,
      "available_seats": 205
    }
  ]
}
```

#### `POST /api/v1/events`
Create a new scheduled event.

**Request Body:**
```json
{
  "title": "Python AI Workshop",
  "venue_id": 2,
  "start_time": "2026-12-15T10:00:00Z",
  "end_time": "2026-12-15T14:00:00Z",
  "capacity": 40,
  "description": "Hands-on LangGraph session",
  "category": "workshop",
  "organizer": "Dev Team"
}
```

**Response (`201 Created`):**
```json
{
  "id": 5,
  "title": "Python AI Workshop",
  "venue_id": 2,
  "status": "scheduled",
  "capacity": 40,
  "available_seats": 40
}
```

#### `GET /api/v1/events/{id}`
Retrieve event details, venue specs, and confirmed participant list.

#### `PATCH /api/v1/events/{id}`
Update event schedule, venue, or capacity while enforcing room constraints.

#### `DELETE /api/v1/events/{id}`
Cancel an event and automatically cascade cancellation to all registered tickets.

---

### 2.2 Venues Resource

#### `GET /api/v1/venues`
List all active venues, locations, hourly rates, and capacity limits.

**Response (`200 OK`):**
```json
[
  {
    "id": 1,
    "name": "Grand Ballroom",
    "location": "Building A, Level 1",
    "capacity": 300,
    "amenities": ["stage", "4k_projector", "sound_system", "catering_kitchen"],
    "hourly_rate": 450.0,
    "is_active": true
  },
  {
    "id": 2,
    "name": "Innovation Hub",
    "location": "Building B, Level 3",
    "capacity": 80,
    "amenities": ["whiteboards", "dual_screens", "high_speed_wifi"],
    "hourly_rate": 180.0,
    "is_active": true
  }
]
```

#### `GET /api/v1/venues/availability`
Query whether a specific venue or any venues are available in a time window.
- **Query Params**: `start_time` (ISO-8601), `end_time` (ISO-8601), `min_capacity` (int), `venue_id` (optional int)

---

### 2.3 Registrations Resource

#### `POST /api/v1/registrations`
Register an attendee for an event.

**Request Body:**
```json
{
  "event_id": 1,
  "participant_name": "Sarah Connor",
  "participant_email": "sarah@example.com",
  "ticket_type": "vip"
}
```

**Response (`201 Created`):**
```json
{
  "registration_id": 12,
  "event_id": 1,
  "event_title": "Annual AI Builders Summit",
  "participant_name": "Sarah Connor",
  "participant_email": "sarah@example.com",
  "ticket_type": "vip",
  "status": "confirmed",
  "remaining_seats": 204
}
```

#### `DELETE /api/v1/registrations/{id}`
Cancel an active registration ticket.

---

### 2.4 Authentication Resource (`/api/v1/auth`)

#### `POST /api/v1/auth/register`
Create a new user account.

**Request Body:**
```json
{
  "email": "user@example.com",
  "password": "SecurePassword123!",
  "full_name": "Jane Doe",
  "role": "attendee"
}
```

#### `POST /api/v1/auth/login`
Authenticate and obtain a JWT bearer token.

**Response (`200 OK`):**
```json
{
  "access_token": "eyJhbGciOiJIUzI1Ni...",
  "token_type": "bearer",
  "expires_in": 3600
}
```

#### `GET /api/v1/auth/me`
Retrieve the authenticated user's profile and permissions.
