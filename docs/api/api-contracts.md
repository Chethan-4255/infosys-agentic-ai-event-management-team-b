# API Specifications & Contracts

This document is the API contract for the **Smart Event Management Platform**. Every endpoint listed here is implemented and covered by tests in `backend/tests/`.

> [!NOTE]
> - Base URL (development): `http://localhost:8000`
> - Interactive docs (Swagger UI): `http://localhost:8000/docs`
> - Data format: `application/json`
> - All timestamps are UTC in ISO-8601 form: `2027-01-15T10:00:00Z`

---

## 1. Authentication

Log in with `POST /api/auth/login` (or register) to get an `access_token`. Send it on every other request:

```http
Authorization: Bearer <access_token>
```

The token is a JWT that expires after `ACCESS_TOKEN_EXPIRE_MINUTES` (24 hours by default). There are two roles:

| Role | Can do |
| :--- | :--- |
| `USER` | Search and view events and venues, register and cancel their own registrations, use the AI assistant |
| `ADMIN` | Everything a user can, plus create, update and cancel events, manage venues, see participant lists, and manage users |

New accounts created through `POST /api/auth/register` are always `USER`. An admin is created with the seed script or by another admin through `POST /api/users`.

---

## 2. Endpoint Overview

| Method | Endpoint | Access | Purpose |
| :--- | :--- | :--- | :--- |
| `GET` | `/health` | Public | API and database readiness |
| `POST` | `/api/auth/register` | Public | Create a USER account and log in |
| `POST` | `/api/auth/login` | Public | Get an access token |
| `GET` | `/api/auth/me` | Logged in | Current user's profile |
| `POST` | `/api/events` | Admin | Create an event |
| `GET` | `/api/events` | Logged in | Search and list events |
| `GET` | `/api/events/{id}` | Logged in | One event with seat counts |
| `PUT` | `/api/events/{id}` | Admin | Update an event |
| `DELETE` | `/api/events/{id}` | Admin | Cancel an event and its registrations |
| `POST` | `/api/venues` | Admin | Create a venue |
| `GET` | `/api/venues` | Logged in | List venues |
| `GET` | `/api/venues/{id}` | Logged in | One venue |
| `PUT` | `/api/venues/{id}` | Admin | Update a venue |
| `GET` | `/api/venues/availability` | Logged in | Availability of every suitable venue |
| `GET` | `/api/venues/{id}/availability` | Logged in | Availability of one venue |
| `POST` | `/api/events/{id}/register` | Logged in | Register the current user |
| `DELETE` | `/api/events/{id}/register` | Logged in | Cancel the current user's registration |
| `GET` | `/api/events/{id}/registrations` | Admin | Participant list of an event |
| `GET` | `/api/registrations/me` | Logged in | Current user's registrations |
| `GET` | `/api/users` | Admin | List users |
| `POST` | `/api/users` | Admin | Create a user with a chosen role |
| `GET` | `/api/users/{id}` | Admin | One user |
| `PATCH` | `/api/users/{id}` | Admin | Change name, role, or active status |
| `POST` | `/api/chat` | Logged in | Send a message to the AI assistant |

---

## 3. Error Format

| Status | Meaning | Body |
| :--- | :--- | :--- |
| `400` | The request breaks a business rule | `{"detail": "Requested capacity (500) exceeds venue 'Innovation Hub' capacity (80)."}` |
| `401` | Missing, invalid, or expired token; wrong email or password | `{"detail": "Invalid or expired access token."}` |
| `403` | Logged in but not allowed, or the account is suspended | `{"detail": "Admin access is required for this action."}` |
| `404` | The event, venue, registration, or user does not exist | `{"detail": "Event 99 not found."}` |
| `409` | Clash with existing data (double booking, duplicate, full event) | `{"detail": "...", "conflicts": [...]}` |
| `422` | A field is missing or has an invalid value | See below |

A `409` for a venue double booking also lists the bookings in the way:

```json
{
  "detail": "Venue 'Innovation Hub' is already booked during the requested time.",
  "conflicts": [
    {
      "id": 2,
      "title": "LangGraph Hands-On Workshop",
      "start_time": "2027-01-15T10:00:00Z",
      "end_time": "2027-01-15T14:00:00Z",
      "status": "scheduled"
    }
  ]
}
```

Validation errors (`422`) use this shape. `details[].msg` is safe to show next to the field named in `details[].loc`:

```json
{
  "error": "Validation error",
  "details": [
    {
      "type": "value_error",
      "loc": ["body", "password"],
      "msg": "Value error, Password must contain at least one uppercase letter."
    }
  ],
  "timestamp": "2027-01-15T10:00:00Z"
}
```

---

## 4. Health

### `GET /health`

```json
{ "status": "ok", "database": "ready", "timestamp": "2027-01-15T10:00:00Z" }
```

Returns `503` with `{"detail": "Database unavailable: ..."}` when the database cannot be reached.

---

## 5. Auth Endpoints

### `POST /api/auth/register`

```json
{ "name": "Alice Smith", "email": "alice@example.com", "password": "S3cure!pass" }
```

Password rules: at least 8 characters, with one uppercase letter, one digit, and one special character.

**`201 Created`** (also returned by login, with status `200`):

```json
{
  "access_token": "eyJhbGciOiJIUzI1NiIs...",
  "token_type": "bearer",
  "expires_in": 86400,
  "user": {
    "id": 5,
    "name": "Alice Smith",
    "email": "alice@example.com",
    "role": "USER",
    "is_active": true,
    "created_at": "2027-01-15T10:00:00Z"
  }
}
```

Errors: `409` email already registered, `422` invalid input.

### `POST /api/auth/login`

```json
{ "email": "alice@example.com", "password": "S3cure!pass" }
```

Errors: `401` incorrect email or password (the same message for both), `403` account suspended.

### `GET /api/auth/me`

Returns the `user` object shown above for the token's owner.

---

## 6. Event Endpoints

### Event object

```json
{
  "id": 2,
  "title": "LangGraph Hands-On Workshop",
  "description": "Interactive engineering workshop on stateful multi-agent orchestration.",
  "venue_id": 2,
  "venue_name": "Innovation Hub",
  "venue_location": "Building B, Level 3",
  "start_time": "2027-01-15T13:00:00Z",
  "end_time": "2027-01-15T16:00:00Z",
  "capacity": 60,
  "status": "scheduled",
  "category": "workshop",
  "organizer": "Developer Relations",
  "created_by": 1,
  "confirmed_registrations": 12,
  "available_seats": 48,
  "created_at": "2027-01-10T09:00:00Z",
  "updated_at": "2027-01-10T09:00:00Z"
}
```

`status` is `scheduled`, `cancelled`, or `completed`.

### `POST /api/events` (admin)

```json
{
  "title": "Python AI Workshop",
  "venue_id": 2,
  "start_time": "2027-01-20T10:00:00Z",
  "end_time": "2027-01-20T14:00:00Z",
  "capacity": 40,
  "description": "Hands-on LangGraph session",
  "category": "workshop",
  "organizer": "Dev Team"
}
```

`title`, `venue_id`, `start_time`, `end_time`, and `capacity` are required. Returns `201` with the event object.

Errors: `400` venue inactive or too small, `404` venue not found, `409` venue already booked, `422` invalid input (including an end time before the start time).

### `GET /api/events`

Every query parameter is optional.

| Parameter | Type | Meaning |
| :--- | :--- | :--- |
| `query` | string | Keyword matched in the title or description |
| `category` | string | For example `workshop` |
| `status` | `scheduled` \| `cancelled` \| `completed` | Event status |
| `venue_id` | integer | Events at one venue |
| `start_date` | `YYYY-MM-DD` | Events on or after this date |
| `end_date` | `YYYY-MM-DD` | Events on or before this date |
| `limit` | 1–100, default 20 | Maximum number of results |

```json
{ "count": 1, "events": [ { "id": 2, "title": "LangGraph Hands-On Workshop", "...": "..." } ] }
```

Results are ordered by start time.

### `GET /api/events/{id}`

Returns one event object. The participant list is not included; admins use `GET /api/events/{id}/registrations`.

### `PUT /api/events/{id}` (admin)

Send only the fields to change. All the booking rules are checked again.

```json
{ "title": "Cloud & AI Meetup", "capacity": 50 }
```

Errors: `400` venue inactive or too small, `404` event or new venue not found, `409` event is cancelled, capacity below the number already registered, or venue booked at the new time.

### `DELETE /api/events/{id}` (admin)

Cancels the event and every confirmed registration for it. The event is kept with status `cancelled`. Optional query parameter: `reason`.

```json
{
  "event_id": 2,
  "title": "LangGraph Hands-On Workshop",
  "status": "cancelled",
  "reason": "Speaker rescheduled",
  "cancelled_registrations_count": 12,
  "cancelled_at": "2027-01-12T08:30:00Z"
}
```

Errors: `404` not found, `409` already cancelled.

---

## 7. Venue Endpoints

### Venue object

```json
{
  "id": 2,
  "name": "Innovation Hub",
  "location": "Building B, Level 3",
  "capacity": 80,
  "amenities": ["whiteboards", "dual_screens", "high_speed_wifi"],
  "hourly_rate": 180.0,
  "is_active": true
}
```

### `POST /api/venues` (admin)

```json
{ "name": "Innovation Hub", "location": "Building B, Level 3", "capacity": 80 }
```

Optional: `amenities` (list of strings), `hourly_rate`, `is_active`. Returns `201` with the venue object. Errors: `409` name already used (capital letters are ignored).

### `GET /api/venues`

Returns a list of venue objects ordered by name. Inactive venues are left out. An admin can add `?include_inactive=true`.

### `GET /api/venues/{id}`

Returns one venue object, or `404`.

### `PUT /api/venues/{id}` (admin)

Send only the fields to change. Errors: `404` not found, `409` name already used, or the new capacity is below an upcoming event already booked there.

### `GET /api/venues/{id}/availability`

| Parameter | Required | Meaning |
| :--- | :---: | :--- |
| `start_time` | Yes | Start of the window, ISO-8601 |
| `end_time` | Yes | End of the window, must be after the start |
| `min_capacity` | No (default 1) | Smallest capacity needed |

```json
{
  "venue": { "id": 2, "name": "Innovation Hub", "...": "..." },
  "available": false,
  "reason": "Venue 'Innovation Hub' is already booked during the requested time.",
  "conflicts": [
    {
      "id": 2,
      "title": "LangGraph Hands-On Workshop",
      "start_time": "2027-01-15T13:00:00Z",
      "end_time": "2027-01-15T16:00:00Z",
      "status": "scheduled"
    }
  ]
}
```

When the venue is free, `available` is `true`, `reason` is `null`, and `conflicts` is empty. A venue is unavailable when it is inactive, too small, or has a non-cancelled event overlapping the window. An event that ends exactly when the window starts does not count as a conflict.

Errors: `400` end time not after start time, `404` venue not found.

### `GET /api/venues/availability`

Same parameters. Returns a list of the availability objects above, one for every active venue that is large enough, smallest venue first. Venues that are taken are included with `available: false`.

---

## 8. Registration Endpoints

A registration always belongs to the logged-in user. A user can hold one confirmed registration per event and may register again after cancelling.

### Registration object

```json
{
  "id": 12,
  "event_id": 2,
  "event_title": "LangGraph Hands-On Workshop",
  "event_start_time": "2027-01-15T13:00:00Z",
  "event_end_time": "2027-01-15T16:00:00Z",
  "event_status": "scheduled",
  "venue_name": "Innovation Hub",
  "ticket_type": "standard",
  "status": "confirmed",
  "registered_at": "2027-01-11T09:15:00Z",
  "cancelled_at": null
}
```

`status` is `confirmed` or `cancelled`. `ticket_type` is `standard`, `vip`, `speaker`, or `student`.

### `POST /api/events/{id}/register`

The body is optional; send `{"ticket_type": "student"}` to choose a ticket type. Returns `201` with the registration object.

Errors: `404` event not found, `409` already registered, event full, or event not scheduled.

### `DELETE /api/events/{id}/register`

Cancels the current user's registration and returns it with status `cancelled`. Errors: `404` event not found or the user is not registered.

### `GET /api/registrations/me`

Returns a list of the current user's registration objects, newest first, including cancelled ones. `event_status` shows when the event itself was cancelled.

### `GET /api/events/{id}/registrations` (admin)

Returns the confirmed participants in sign-up order. Add `?include_cancelled=true` to include cancelled registrations.

```json
[
  {
    "id": 12,
    "user_id": 5,
    "participant_name": "Alice Smith",
    "participant_email": "alice@example.com",
    "ticket_type": "standard",
    "status": "confirmed",
    "registered_at": "2027-01-11T09:15:00Z",
    "cancelled_at": null
  }
]
```

---

## 9. User Management Endpoints (admin)

These return the `user` object shown in section 5. The password hash is never returned.

### `GET /api/users`

Optional filters: `search` (part of a name or email), `role` (`ADMIN` or `USER`), `is_active` (`true` or `false`). Ordered by name.

### `POST /api/users`

```json
{ "name": "Priya Nair", "email": "priya@example.com", "password": "S3cure!pass", "role": "ADMIN" }
```

`role` defaults to `USER`. Returns `201`. Errors: `409` email already registered.

### `GET /api/users/{id}`

Returns one user, or `404`.

### `PATCH /api/users/{id}`

Send any of `name`, `role`, `is_active`. Setting `is_active` to `false` suspends the account: its tokens stop working and it cannot log in.

Errors: `404` not found, `409` when an admin tries to suspend their own account or remove their own admin role.

Every create and update is recorded in the `audit_logs` table with the admin who made it.

---

## 10. AI Assistant

### `POST /api/chat`

Sends one message to the LangGraph agent. The agent acts for the logged-in user: "register me" registers that user, and a regular user asking to create or cancel an event is refused.

```json
{ "message": "Find an AI workshop and register me.", "session_id": "chat-1" }
```

| Field | Required | Meaning |
| :--- | :---: | :--- |
| `message` | Yes | 1–4000 characters, not blank |
| `session_id` | No | Reuse the same value to continue a conversation. One is generated when omitted. Conversations are stored per user. |

**`200 OK`:**

```json
{
  "session_id": "chat-1",
  "response": {
    "answer": "You are registered for the LangGraph Hands-On Workshop.",
    "intent": "registration",
    "actions_taken": ["search_events", "check_venue_availability", "register_participant"],
    "data": [ { "tool": "search_events", "success": true, "data": { "count": 1, "events": [] } } ],
    "sources": [],
    "follow_up_questions": ["Would you like to see the cancellation policy?"]
  },
  "execution_logs": [
    { "node": "agent", "status": "completed", "duration_ms": 1105.3, "tool_calls": ["search_events"] },
    { "node": "tools", "tool": "search_events", "success": true, "duration_ms": 14.2 },
    { "node": "format_output", "status": "completed", "duration_ms": 412.0 }
  ],
  "timestamp": "2027-01-15T10:00:05Z"
}
```

`intent` is one of `event_management`, `venue_check`, `registration`, `rag_qa`, `general`, `clarification`, `error`. `sources` lists the policy documents used for a knowledge answer. `data` holds the result of the tool that ran, or a list when several tools ran.

Errors: `401` not logged in, `422` blank message, `500` the agent failed (for example the LLM key is missing).

### Tools the agent can call

| Tool | Who | What it does |
| :--- | :--- | :--- |
| `search_events` | Any user | Search events by keyword, category, status, venue, or dates |
| `get_event_details` | Any user | One event; the participant list is added for admins only |
| `check_venue_availability` | Any user | One venue or every suitable venue for a time window |
| `register_participant` | Any user for themselves; admin for any account | Register for an event |
| `cancel_registration` | Any user for themselves; admin for any account | Cancel a registration |
| `create_event` | Admin | Create an event |
| `update_event` | Admin | Update an event |
| `cancel_event` | Admin | Cancel an event |
| `search_event_knowledge` | Any user | Search policy and FAQ documents (RAG) |

The business tools call the same service functions as the REST endpoints, so the same rules apply in chat and in the UI.
