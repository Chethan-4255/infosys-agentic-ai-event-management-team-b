# Backend API Developer Guide

> **Module**: REST API and business logic (FastAPI, Pydantic v2, SQLAlchemy)
> **Code**: `backend/api/`, `backend/schemas/`, `backend/services/`
> **Status**: Implemented. Events, venues, registrations, users, auth, and chat endpoints with CORS enabled.

The full API contract is in [../api/api-contracts.md](../api/api-contracts.md).

---

## A. The Three Layers

```text
api/        Routers. Read the request, check who is calling, call a service, return the result.
services/   Business rules. No FastAPI imports. Raise errors from services/exceptions.py.
schemas/    Pydantic models for request bodies and responses.
```

A router should stay a few lines long. Any rule ("an event cannot exceed its venue's capacity") goes in a service, because the agent tools in `backend/tools/` call the same services. A rule written in a router would not apply in the chat.

```text
REST:  router ──► service ──► models ──► PostgreSQL
Chat:  agent ──► tool ──► the same service ──► PostgreSQL
```

---

## B. Setup

From `backend/`:

```bash
uv sync
cp .env.example .env            # set DATABASE_URL, JWT_SECRET_KEY, GROQ_API_KEY
uv run alembic upgrade head
uv run python -m database.seed --admin-email admin@example.com --admin-name "Team Admin"
uv run uvicorn api.chat:app --reload --port 8000
```

Open http://localhost:8000/docs. Log in with `POST /api/auth/login`, click **Authorize**, and paste the `access_token`.

---

## C. Adding an Endpoint

**1. Schema** in `schemas/`:

```python
class VenueCreate(BaseModel):
    """Body of POST /api/venues."""

    name: str = Field(..., min_length=1, max_length=150, description="Unique venue name.")
    capacity: int = Field(..., ge=1, description="Maximum number of people the venue holds.")
```

**2. Service** in `services/`:

```python
def create_venue(session: Session, data: VenueCreate) -> Venue:
    """Create a venue.

    Raises:
        ConflictError: another venue already has this name.
    """
    _ensure_name_is_free(session, data.name)
    venue = Venue(**data.model_dump())
    session.add(venue)
    session.commit()
    return venue
```

**3. Route** in `api/`:

```python
@router.post("", response_model=VenueRead, status_code=status.HTTP_201_CREATED)
def create_venue(data: VenueCreate, _admin: AdminUser, db: DbSession) -> Venue:
    """Create a venue. ADMIN only."""
    return venue_service.create_venue(db, data)
```

**4. Mount** a new router in `api/chat.py` with `app.include_router(...)`.

**5. Test and document** it (sections E and F).

---

## D. Errors

Raise one of these from a service. `api/errors.py` turns it into the response; routers need no `try`/`except`.

| Raise | HTTP status | Use for |
| :--- | :---: | :--- |
| `NotFoundError("Event 99 not found.")` | 404 | The row does not exist |
| `ConflictError("...")` | 409 | Double booking, duplicate, full event |
| `InvalidInputError("...")` | 400 | Values that break a business rule |
| `PermissionDeniedError("...")` | 403 | The user may not do this |

The message is shown to the user, so write it as a full, clear sentence. Pass `details={...}` to attach extra data, such as the conflicting bookings.

Field validation belongs in the Pydantic schema and produces a `422` automatically.

---

## E. Access Control

```python
from api.deps import AdminUser, CurrentUser, DbSession
```

- `CurrentUser`: any logged-in user. `401` without a valid token.
- `AdminUser`: admins only. `403` for a regular user.
- `DbSession`: a database session for this request.

Every endpoint except `/health`, `/api/auth/register`, and `/api/auth/login` requires a login.

---

## F. Testing

```bash
uv run pytest                      # everything
uv run pytest tests/test_events_api.py
```

Write a service test and an API test for each feature:

```python
def test_create_reports_a_double_booking(client, admin, venue):
    client.post("/api/events", json=new_event(venue.id), headers=auth_headers(admin))

    response = client.post("/api/events", json=new_event(venue.id), headers=auth_headers(admin))

    assert response.status_code == 409
```

Fixtures and helpers: `client` and `db_session` in `tests/conftest.py`; `make_user`, `make_venue`, `make_event`, `make_registration`, and `auth_headers` in `tests/factories.py`.

Cover the normal case, each business rule being broken, invalid input, and who is allowed to call the endpoint.

---

## G. Conventions

- `from __future__ import annotations` at the top of every module.
- Type hints on every function, and a docstring that lists what it raises.
- `logger = get_logger("services.venues")` from `observability.logger`; never `print()`.
- Read settings with `get_settings()` from `core/config.py`.
- CORS origins are configured through `CORS_ORIGINS` in `.env`.
- When an endpoint is added or changed, update `docs/api/api-contracts.md` in the same pull request.

---

## H. Git Workflow

- Branches: `feature/backend-<topic>`, for example `feature/backend-waitlist-api`.
- Commits: `feat(backend): add waitlist endpoints`, `fix(backend): return 404 for unknown venue`.
- Pull requests include a sample request and response, and pass `uv run pytest`.

---

## I. Open Work

- [ ] An endpoint that returns agent run history for the Agent Activity page, once runs are saved to `agent_runs`.
- [ ] Dashboard statistics endpoint (event, registration, and venue counts).
- [ ] Pagination (`offset`) on the event and user lists.
