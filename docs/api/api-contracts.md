# API Specifications & Contracts

This document is the API contract for the **Smart Event Management Platform**. Every endpoint listed here is implemented and covered by tests in `backend/tests/`.

> [!NOTE]
> - Base URL (development): `http://localhost:8000`
> - Interactive docs (Swagger UI): `http://localhost:8000/docs`
> - Data format: `application/json`
> - All timestamps are UTC in ISO-8601 form: `2027-01-15T10:00:00Z`

---

## 1. Authentication

Events and venues can be read without logging in, and a visitor can also talk to the AI assistant. Everything that changes data needs a login. Log in with `POST /api/auth/login` (or register) to get an `access_token` and send it with the request:

```http
Authorization: Bearer <access_token>
```

The token is a JWT that expires after `ACCESS_TOKEN_EXPIRE_MINUTES` (24 hours by default).

| Who | Can do |
| :--- | :--- |
| Visitor (no token) | Search and view events and venues, check venue availability, ask the AI assistant questions |
| `USER` | Everything a visitor can, plus register and cancel their own registrations, in the UI or through the assistant |
| `ADMIN` | Everything a user can, plus create, update and cancel events, manage venues, see participant lists, manage users, and see the assistant's run history |

On the public endpoints the token is optional. `GET /api/venues` and `POST /api/chat` look at the token when one is sent, so an invalid or expired token there is answered with `401` and not treated as a visitor.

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
| `GET` | `/api/events` | Public | Search and list events |
| `GET` | `/api/events/{id}` | Public | One event with seat counts |
| `PUT` | `/api/events/{id}` | Admin | Update an event |
| `DELETE` | `/api/events/{id}` | Admin | Cancel an event and its registrations |
| `POST` | `/api/venues` | Admin | Create a venue |
| `GET` | `/api/venues` | Public | List venues |
| `GET` | `/api/venues/{id}` | Public | One venue |
| `PUT` | `/api/venues/{id}` | Admin | Update a venue |
| `GET` | `/api/venues/availability` | Public | Availability of every suitable venue |
| `GET` | `/api/venues/{id}/availability` | Public | Availability of one venue |
| `POST` | `/api/events/{id}/register` | Logged in | Register the current user |
| `DELETE` | `/api/events/{id}/register` | Logged in | Cancel the current user's registration |
| `GET` | `/api/events/{id}/registrations` | Admin | Participant list of an event |
| `GET` | `/api/registrations/me` | Logged in | Current user's registrations |
| `GET` | `/api/users` | Admin | List users |
| `POST` | `/api/users` | Admin | Create a user with a chosen role |
| `GET` | `/api/users/{id}` | Admin | One user |
| `PATCH` | `/api/users/{id}` | Admin | Change name, role, or active status |
| `POST` | `/api/uploads/images` | Admin | Upload an event image |
| `GET` | `/uploads/{key}` | Public | An uploaded image, when images are stored on the local disk |
| `POST` | `/api/chat` | Public | Send a message to the AI assistant, as a visitor or as the logged-in user |
| `GET` | `/api/agent/runs` | Admin | What the assistant was asked and which tools it called |

---

## 3. Error Format

| Status | Meaning | Body |
| :--- | :--- | :--- |
| `400` | The request breaks a business rule | `{"detail": "Requested capacity (500) exceeds venue 'MCCIA Trade Tower Hall' capacity (350)."}` |
| `401` | Missing, invalid, or expired token; wrong email or password | `{"detail": "Invalid or expired access token."}` |
| `403` | Logged in but not allowed, or the account is suspended | `{"detail": "Admin access is required for this action."}` |
| `404` | The event, venue, registration, or user does not exist | `{"detail": "Event 99 not found."}` |
| `409` | Clash with existing data (double booking, duplicate, full event) | `{"detail": "...", "conflicts": [...]}` |
| `422` | A field is missing or has an invalid value | See below |

A `409` for a venue double booking also lists the bookings in the way:

```json
{
  "detail": "Venue 'MCCIA Trade Tower Hall' is already booked during the requested time.",
  "conflicts": [
    {
      "id": 2,
      "title": "On-Device AI for Mobile Workshop",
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
  "title": "On-Device AI for Mobile Workshop",
  "description": "A hands-on workshop on running models on phones.",
  "venue_id": 2,
  "venue_name": "MCCIA Trade Tower Hall",
  "venue_location": "Senapati Bapat Rd, Pune, Maharashtra",
  "start_time": "2027-01-15T05:00:00Z",
  "end_time": "2027-01-15T11:00:00Z",
  "capacity": 120,
  "status": "scheduled",
  "category": "workshop",
  "organizer": "Pune Mobile Developers",
  "image_url": "https://images.example.com/events/2027/01/3f9a0c5b7d1e4f60a2b8c4d6e8f01234.webp",
  "created_by": 1,
  "confirmed_registrations": 12,
  "available_seats": 108,
  "ticket_types": [
    {
      "id": 4,
      "name": "Workshop pass",
      "price": 599,
      "seats": null,
      "description": "Lab seat with a test phone.",
      "registered": 12,
      "seats_left": 108
    }
  ],
  "created_at": "2027-01-10T09:00:00Z",
  "updated_at": "2027-01-10T09:00:00Z"
}
```

`status` is `scheduled`, `cancelled`, or `completed`. `image_url` is `null` when the event has no image. `category` is free text stored in lower case; the seed data uses `hackathon`, `ai-ml`, `ideathon`, `competition`, `workshop`, and `conference`. An event is free when `ticket_types` is empty. Otherwise each ticket type has a `price` in whole rupees (`0` is free) and, optionally, its own `seats`; `null` seats means it shares the event's seats. `seats_left` is limited by both. Ticket types are listed cheapest first. The app records registrations only and takes no payments.

`POST /api/events` accepts an optional `ticket_types` list of `{"name", "price", "seats", "description"}`. `PUT /api/events/{id}` accepts the event's full `ticket_types` list: items with an `id` are changed, items without one are added, and ticket types left out are removed. Leave the field out to keep them as they are. At most 10 per event, names unique per event. A ticket type cannot keep more seats than the event (`400`), and one that people hold cannot be removed or given fewer seats than its holders (`409`).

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
  "organizer": "Dev Team",
  "image_url": "https://images.example.com/events/2027/01/3f9a0c5b7d1e4f60a2b8c4d6e8f01234.webp"
}
```

`title`, `venue_id`, `start_time`, `end_time`, and `capacity` are required. Returns `201` with the event object.

`image_url` is optional. Upload the picture first with `POST /api/uploads/images` (section 11) and send the `url` it returns. The value must be an `http(s)` address or a path that starts with `/`, 500 characters at most.

Errors: `400` venue inactive or too small, `404` venue not found, `409` venue already booked, `422` invalid input (including an end time before the start time).

### `GET /api/events` (public)

No login is needed. Every query parameter is optional.

| Parameter | Type | Meaning |
| :--- | :--- | :--- |
| `query` | string | Keyword matched in the title or description |
| `category` | string | For example `workshop` |
| `status` | `scheduled` \| `cancelled` \| `completed` | Event status |
| `venue_id` | integer | Events at one venue |
| `location` | string | Text looked for in the venue's name or location, ignoring case. `location=Bengaluru` returns the events held in Bengaluru |
| `start_date` | `YYYY-MM-DD` | Events on or after this date |
| `end_date` | `YYYY-MM-DD` | Events on or before this date |
| `limit` | 1–100, default 20 | Maximum number of results |

```json
{ "count": 1, "events": [ { "id": 2, "title": "On-Device AI for Mobile Workshop", "...": "..." } ] }
```

Results are ordered by start time. The filters can be combined, for example `GET /api/events?category=hackathon&location=Bengaluru`.

### `GET /api/events/{id}` (public)

Returns one event object. No login is needed. The participant list is not included; admins use `GET /api/events/{id}/registrations`.

### `PUT /api/events/{id}` (admin)

Send only the fields to change. All the booking rules are checked again.

```json
{ "title": "Cloud & AI Meetup", "capacity": 50 }
```

To change the image send a new `image_url`. To remove it send `"image_url": null`. When the field is left out the image stays as it is.

Errors: `400` venue inactive or too small, `404` event or new venue not found, `409` event is cancelled, capacity below the number already registered, or venue booked at the new time.

### `DELETE /api/events/{id}` (admin)

Cancels the event and every confirmed registration for it. The event is kept with status `cancelled`. Optional query parameter: `reason`.

```json
{
  "event_id": 2,
  "title": "On-Device AI for Mobile Workshop",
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
  "name": "MCCIA Trade Tower Hall",
  "location": "Senapati Bapat Rd, Pune, Maharashtra",
  "capacity": 350,
  "amenities": ["Wi-Fi", "Projector", "Parking", "Power backup"],
  "hourly_rate": 15000.0,
  "is_active": true,
  "latitude": 18.524179,
  "longitude": 73.829666
}
```

`latitude` and `longitude` place the venue on the home page map. When a venue is created, or its name or address changes, the API looks them up from the address with OpenStreetMap's Nominatim service, trying the name with the address, then the address, then only "City, State". When nothing is found they are `null`, the venue is still saved, and the map leaves it out. A host can also send both values to set the position by hand. `GEOCODING_ENABLED=false` turns the lookup off.

`location` is written as "street or area, City, State". The seeded venues all end with ", City, State", and the frontend reads the city and the state from the last two parts.

### `POST /api/venues` (admin)

```json
{ "name": "MCCIA Trade Tower Hall", "location": "Senapati Bapat Rd, Pune, Maharashtra", "capacity": 350 }
```

Optional: `amenities` (list of strings), `hourly_rate`, `is_active`, `latitude` and `longitude`. Returns `201` with the venue object. Errors: `409` name already used (capital letters are ignored).

### `GET /api/venues` (public)

Returns a list of venue objects ordered by name. No login is needed. Inactive venues are left out. An admin can add `?include_inactive=true`; for a visitor or a regular user the parameter is ignored.

### `GET /api/venues/{id}` (public)

Returns one venue object, or `404`. No login is needed.

### `PUT /api/venues/{id}` (admin)

Send only the fields to change. Errors: `404` not found, `409` name already used, or the new capacity is below an upcoming event already booked there.

### `GET /api/venues/{id}/availability` (public)

No login is needed.

| Parameter | Required | Meaning |
| :--- | :---: | :--- |
| `start_time` | Yes | Start of the window, ISO-8601 |
| `end_time` | Yes | End of the window, must be after the start |
| `min_capacity` | No (default 1) | Smallest capacity needed |

```json
{
  "venue": { "id": 2, "name": "MCCIA Trade Tower Hall", "...": "..." },
  "available": false,
  "reason": "Venue 'MCCIA Trade Tower Hall' is already booked during the requested time.",
  "conflicts": [
    {
      "id": 2,
      "title": "On-Device AI for Mobile Workshop",
      "start_time": "2027-01-15T13:00:00Z",
      "end_time": "2027-01-15T16:00:00Z",
      "status": "scheduled"
    }
  ]
}
```

When the venue is free, `available` is `true`, `reason` is `null`, and `conflicts` is empty. A venue is unavailable when it is inactive, too small, or has a non-cancelled event overlapping the window. An event that ends exactly when the window starts does not count as a conflict.

Errors: `400` end time not after start time, `404` venue not found.

### `GET /api/venues/availability` (public)

Same parameters, and no login is needed. Returns a list of the availability objects above, one for every active venue that is large enough, smallest venue first. Venues that are taken are included with `available: false`.

---

## 8. Registration Endpoints

A registration always belongs to the logged-in user. A user can hold one confirmed registration per event and may register again after cancelling.

### Registration object

```json
{
  "id": 12,
  "event_id": 2,
  "event_title": "On-Device AI for Mobile Workshop",
  "event_start_time": "2027-01-15T13:00:00Z",
  "event_end_time": "2027-01-15T16:00:00Z",
  "event_status": "scheduled",
  "venue_name": "MCCIA Trade Tower Hall",
  "ticket_type": "Workshop pass",
  "ticket_type_id": 4,
  "ticket_price": 599,
  "status": "confirmed",
  "registered_at": "2027-01-11T09:15:00Z",
  "cancelled_at": null
}
```

`status` is `confirmed` or `cancelled`. `ticket_type` and `ticket_price` are the ticket's name and price when the person registered, so a later price change does not alter them. On an event without ticket types, `ticket_type` is `standard` and `ticket_price` and `ticket_type_id` are `null`.

### `POST /api/events/{id}/register`

The body is needed only when the event has more than one ticket type: send `{"ticket_type_id": 4}` or `{"ticket_type": "VIP"}` (the name, any case). With one ticket type it is used automatically. Returns `201` with the registration object.

Errors: `400` unknown ticket type, or none chosen on an event with several; `404` event not found; `409` already registered, event full, ticket type sold out, or event not scheduled.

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
    "ticket_type": "Workshop pass",
    "ticket_price": 599,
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

The assistant works like a tool-calling chatbot. The LLM does nothing by itself: for every step it calls one of the tools listed at the end of this section, and the tools call the same service functions as the REST endpoints. The response lists every tool call, so the UI can show each step.

### `POST /api/chat` (public)

Sends one message to the LangGraph agent.

- With a token, the agent acts for the logged-in user: "register me" registers that user, and a regular user asking to create or cancel an event is refused.
- Without a token, the agent runs for a visitor. It can search events, list venues, check availability and answer policy questions. A tool that changes data answers "You must be logged in to do this.", and the assistant asks the visitor to log in.

```json
{ "message": "Find the mobile AI workshop and register me.", "session_id": "chat-1" }
```

| Field | Required | Meaning |
| :--- | :---: | :--- |
| `message` | Yes | 1–4000 characters, not blank |
| `session_id` | No | Reuse the same value to continue a conversation. One is generated when omitted. Conversations are stored per user; visitors have their own space, so a visitor cannot continue a user's conversation. |

**`200 OK`:**

```json
{
  "session_id": "chat-1",
  "response": {
    "answer": "You are registered for the On-Device AI for Mobile Workshop.",
    "intent": "registration",
    "actions_taken": ["search_events", "register_participant"],
    "data": [ { "tool": "search_events", "success": true, "data": { "count": 1, "events": [] } } ],
    "sources": [],
    "follow_up_questions": ["Would you like to see your registrations?"],
    "tool_calls": [
      {
        "id": "call_x7Hq",
        "name": "search_events",
        "arguments": { "query": "mobile AI", "category": "workshop" },
        "success": true,
        "error": null,
        "result": { "count": 1, "events": [ { "id": 5, "title": "On-Device AI for Mobile Workshop", "...": "..." } ] },
        "duration_ms": 14.2
      },
      {
        "id": "call_p2Lm",
        "name": "register_participant",
        "arguments": { "event_id": 5 },
        "success": true,
        "error": null,
        "result": { "registration": { "id": 12, "...": "..." }, "event_title": "On-Device AI for Mobile Workshop", "remaining_seats": 107 },
        "duration_ms": 21.7
      }
    ]
  },
  "execution_logs": [
    { "node": "agent", "status": "completed", "duration_ms": 1105.3, "tool_calls": ["search_events"] },
    { "node": "tools", "tool": "search_events", "tool_call_id": "call_x7Hq", "success": true, "duration_ms": 14.2 },
    { "node": "format_output", "status": "completed", "duration_ms": 412.0 }
  ],
  "timestamp": "2027-01-15T10:00:05Z"
}
```

`intent` is one of `event_management`, `venue_check`, `registration`, `rag_qa`, `general`, `clarification`, `error`. `sources` lists the policy documents used for a knowledge answer. `data` holds the result of the tool that ran, or a list when several tools ran.

`events` lists the events the answer is about, in the order it names them, read fresh from the database in the same shape as `GET /api/events/{id}`. Only events that a tool returned in this turn can be listed. The chat shows them as cards with the picture and a link. The answer itself may use light Markdown: `**bold**`, bullet and numbered lists and `### ` headings.

`tool_calls` has one record for every tool the agent ran in this turn, in the order they ran. Unlike `actions_taken`, a tool that ran twice is listed twice. It is an empty list when no tool was needed and when the turn ended in an error.

| Field | Type | Meaning |
| :--- | :--- | :--- |
| `id` | string | The tool call ID the LLM gave this call. The same value is in `execution_logs` as `tool_call_id` |
| `name` | string | Name of the tool |
| `arguments` | object | The arguments the LLM passed to the tool |
| `success` | boolean | `false` when the tool reported an error |
| `error` | string or `null` | The error message, for example `"Only an admin can do this."`. `null` when the tool succeeded |
| `result` | object, list, or `null` | The `data` block of the tool's result. A failed tool may still have one, for example the `conflicts` of a double booking |
| `duration_ms` | number or `null` | How long the tool took |

A refused step looks like this:

```json
{
  "id": "call_9KdT",
  "name": "create_venue",
  "arguments": { "name": "My Own Hall", "location": "MG Rd, Pune, Maharashtra", "capacity": 100 },
  "success": false,
  "error": "Only an admin can do this.",
  "result": null,
  "duration_ms": 0.4
}
```

Errors: `401` a token was sent but it is invalid or expired, `403` the account is suspended, `422` blank message, `429` too many messages (below), `500` the agent failed (for example the LLM key is missing).

**Message limits.** Every message costs LLM calls, so the number of messages is limited over a moving window of `CHAT_LIMIT_WINDOW_HOURS` (default 6): `CHAT_LIMIT_PER_USER` (50) for a logged-in attendee, `CHAT_LIMIT_PER_GUEST` (20) for a visitor, counted by IP address, and `CHAT_LIMIT_ALL_GUESTS` (300) for all visitors together. Hosts (`ADMIN`) have no limit. Over a limit the answer is `429` with a `Retry-After` header in seconds:

```json
{ "detail": "You have sent 50 messages to the assistant in the last 6 hours, which is the limit. You can send more after 7 Dec, 3:40 pm." }
```

### `GET /api/chat/sessions` (logged in)

The logged-in user's conversations with the assistant, most recently used first. Visitors have no saved conversations.

| Query | Default | Meaning |
| :--- | :--- | :--- |
| `limit` | 30 | 1–100 |

```json
[
  {
    "session_id": "6f1c0d2e-9a4b-4c1e-8f7a-2b3c4d5e6f70",
    "title": "Find a hackathon in Bengaluru in January and register me",
    "message_count": 4,
    "started_at": "2026-12-06T20:38:12Z",
    "last_active_at": "2026-12-06T20:41:55Z"
  }
]
```

### `GET /api/chat/sessions/{session_id}` (logged in)

One of the user's own conversations, oldest message first, as the chat showed it. Send the same `session_id` to `POST /api/chat` to continue it: the agent gets the last turns back from the database when it no longer remembers the conversation, for example after a restart.

```json
{
  "session_id": "6f1c0d2e-9a4b-4c1e-8f7a-2b3c4d5e6f70",
  "title": "Find a hackathon in Bengaluru in January and register me",
  "turns": [
    {
      "run_id": "48a8a5cb-a6f5-4afb-962a-b9df6d276f42",
      "message": "Find a hackathon in Bengaluru in January and register me",
      "answer": "You're registered for **Namma Hack**.",
      "failed": false,
      "created_at": "2026-12-06T20:38:12Z",
      "tool_calls": [ { "id": "48a8a5cb-...-1", "name": "search_events", "arguments": {}, "success": true, "error": null, "result": null, "duration_ms": 12.0 } ],
      "sources": [],
      "follow_up_questions": ["What have I registered for?"],
      "events": [ { "id": 17, "title": "Namma Hack: 24-Hour Hackathon", "...": "..." } ]
    }
  ]
}
```

A tool result larger than 4000 characters is not stored, so its `result` is `null` here. Errors: `401` not logged in, `404` no such conversation, or it belongs to someone else.

### Policy documents (admin)

The policies the assistant answers from through `search_event_knowledge`. A policy applies to the whole site, to one venue (`venue_id`) or to one event (`event_id`), never both. An event follows its own policies, its venue's and the site-wide ones. Adding one splits it into chunks, embeds them and stores them with pgvector, so the assistant can use it in the next question. The 5 built-in policies are site-wide and are added on the first start, while the knowledge table is empty.

| Method and path | What it does |
| :--- | :--- |
| `GET /api/knowledge` | Documents, most recently changed first. `?event_id=` or `?venue_id=` lists only that one's own; `?scope=site`, `event` or `venue` lists one kind |
| `GET /api/knowledge/{id}` | One document with its whole `text` |
| `POST /api/knowledge` | Add a document, or replace the one with the same title in the same scope. Returns `201` |
| `DELETE /api/knowledge/{id}` | Delete a document and its chunks. Returns `204` |

```json
{ "title": "Team rules", "category": "event_rules", "text": "Namma Hack teams have 2 to 4 members. ...", "event_id": 17 }
```

`text` is 20 to 50,000 characters. Leave out `event_id` and `venue_id` for a site-wide policy. The file name is made from the title and scope: `team_rules.md`, `venue-8-team_rules.md` or `event-17-team_rules.md`.

```json
{
  "id": 6,
  "title": "Hackathon rules",
  "source": "hackathon_rules.md",
  "category": "hackathon_rules",
  "event_id": null,
  "venue_id": null,
  "applies_to": "Whole site",
  "chunk_count": 2,
  "word_count": 316,
  "preview": "Hackathon teams have 2 to 4 members. ...",
  "updated_at": "2026-12-07T09:12:00Z",
  "text": "Hackathon teams have 2 to 4 members. ..."
}
```

`applies_to` is `Whole site`, `Venue: <name>` or `Event: <title>`. `text` (only in the single-document answer) is put back together from the chunks, so line breaks are not kept. Errors: `401` not logged in, `403` not an admin, `404` no such document, event or venue, `422` blank or too short text, or both `event_id` and `venue_id` sent, `503` the text could not be embedded.

### `GET /api/events/{id}/policies` (public)

The rules shown on an event's page: the event's own policies, then its venue's. Site-wide policies are left out. No login is needed.

```json
[
  { "id": 21, "title": "Team rules", "category": "event_rules", "applies_to": "Event: Operation Blackout — Cybersecurity Sprint", "text": "Operation Blackout teams have exactly 3 members. ..." },
  { "id": 20, "title": "Parking and entry", "category": "venue_policy", "applies_to": "Venue: T-Hub Innovation Hall", "text": "T-Hub Innovation Hall has no visitor parking. ..." }
]
```

The assistant's `search_event_knowledge` tool takes an optional `event_id` or `venue_id`. With `event_id` it searches that event's policies, its venue's and the site-wide ones; with `venue_id`, that venue's and the site-wide ones; with neither, everything. Each match carries `applies_to`, and the reply's `sources` name each policy, for example `Parking and entry (Venue: T-Hub Innovation Hall)`.

### Tools the agent can call

| Tool | Who | What it does |
| :--- | :--- | :--- |
| `search_events` | Anyone | Search events by keyword, category, status, venue, `location` (city or venue name), or dates |
| `get_event_details` | Anyone | One event; the participant list is added for admins only |
| `list_venues` | Anyone | List active venues, optionally by `city` (matched in the name or location) and `min_capacity` |
| `check_venue_availability` | Anyone | One venue or every suitable venue for a time window |
| `search_event_knowledge` | Anyone | Search policy and FAQ documents (RAG) |
| `register_participant` | Any user for themselves; admin for any account | Register for an event |
| `cancel_registration` | Any user for themselves; admin for any account | Cancel a registration |
| `list_my_registrations` | Any logged-in user | The user's own registrations with event title, times, venue name, and status |
| `create_event` | Admin | Create an event. Takes an optional `image_url` |
| `update_event` | Admin | Update an event. An empty `image_url` removes the image |
| `cancel_event` | Admin | Cancel an event |
| `create_venue` | Admin | Create a venue: `name`, `location`, `capacity`, `amenities`, optional `hourly_rate` |
| `update_venue` | Admin | Change a venue's `name`, `location`, `capacity`, `amenities`, or `is_active` |

"Anyone" includes a visitor who is not logged in. The business tools call the same service functions as the REST endpoints, so the same rules apply in chat and in the UI. When an admin asks to create an event "at a hall in Bengaluru", the agent calls `list_venues` and `check_venue_availability` to find the venue ID before it calls `create_event`.

Every tool returns `{"success": true, "data": {...}}` or `{"success": false, "error": "..."}`.

### `GET /api/agent/runs` (admin)

Every chat turn is saved: the message, the answer, and each tool call. This endpoint returns the most recent turns, newest first.

| Parameter | Type | Meaning |
| :--- | :--- | :--- |
| `limit` | 1–200, default 50 | Maximum number of runs |

```json
[
  {
    "run_id": "17fb41ef-7426-4a08-a1b8-ab746d5a37cb",
    "session_key": "user-5:chat-1",
    "user_id": 5,
    "user_name": "Alice Smith",
    "user_email": "alice@example.com",
    "user_request": "Find the mobile AI workshop and register me.",
    "intent": "registration",
    "final_response": "You are registered for the On-Device AI for Mobile Workshop.",
    "status": "success",
    "error": null,
    "latency_ms": 1840.5,
    "created_at": "2027-01-15T10:00:05.689952Z",
    "tool_calls": [
      {
        "sequence": 1,
        "tool_name": "search_events",
        "tool_input": { "query": "mobile AI", "category": "workshop" },
        "success": true,
        "error": null,
        "latency_ms": 14.2
      },
      {
        "sequence": 2,
        "tool_name": "register_participant",
        "tool_input": { "event_id": 5 },
        "success": true,
        "error": null,
        "latency_ms": 21.7
      }
    ]
  }
]
```

- `session_key` identifies the conversation: `user-{id}:{session_id}` for a logged-in user and `guest:{session_id}` for a visitor.
- `user_id`, `user_name`, and `user_email` are `null` for a visitor.
- `status` is `success` or `error`. It is `error` when the agent answered with the `error` intent or crashed; `error` then holds the message, and `intent` and `final_response` are `null` after a crash.
- `tool_calls` are in the order they ran; `sequence` starts at 1.

The tool results are stored in the database too (table `tool_calls`, column `tool_output`), but only when their JSON is under 4000 characters. They are not returned by this endpoint. If saving a turn fails, a warning is logged and the chat reply is still sent.

Errors: `401` not logged in, `403` not an admin, `422` `limit` out of range.

---

## 11. Image Uploads

Adding a picture to an event takes two requests: upload the file here, then send the returned `url` as `image_url` to `POST /api/events` or `PUT /api/events/{id}`.

### `POST /api/uploads/images` (admin)

Send the file as `multipart/form-data` in a field named `file`. This is the only endpoint that does not take JSON.

```bash
curl -X POST http://localhost:8000/api/uploads/images \
  -H "Authorization: Bearer <access_token>" \
  -F "file=@poster.jpg"
```

From the browser:

```ts
const form = new FormData();
form.append("file", file);            // a File from <input type="file">
const response = await fetch(`${API_URL}/uploads/images`, {
  method: "POST",
  headers: { Authorization: `Bearer ${token}` },   // do not set Content-Type yourself
  body: form,
});
```

Returns `201`:

```json
{
  "url": "https://images.example.com/events/2027/01/3f9a0c5b7d1e4f60a2b8c4d6e8f01234.webp",
  "key": "events/2027/01/3f9a0c5b7d1e4f60a2b8c4d6e8f01234.webp",
  "width": 1600,
  "height": 900,
  "size_bytes": 148230,
  "content_type": "image/webp"
}
```

| Rule | Value |
| :--- | :--- |
| Accepted files | JPEG, PNG, WebP, GIF (the first frame of an animated picture) |
| Largest file | `MAX_UPLOAD_MB`, 8 MB by default |
| Stored as | WebP, longest side 1600 px at most, without EXIF metadata |
| File name | Chosen by the server. The name of the uploaded file is ignored |

`url` is the public address of the bucket when Cloudflare R2 is configured. In local development it points back at this API, for example `http://localhost:8000/uploads/events/2027/01/....webp`.

Errors: `400` not an image, an unsupported type, a damaged file, or larger than the limit; `401` not logged in; `403` not an admin; `422` the `file` field is missing; `502` the storage service could not save the file.

### `GET /uploads/{key}`

Returns an image that was saved on the local disk, as `image/webp`. No login is needed, so an `<img>` tag can load it. It answers `404` for unknown names, and always when images are stored in Cloudflare R2, which serves them itself.
