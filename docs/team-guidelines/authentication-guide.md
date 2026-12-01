# Authentication & Authorization Developer Guide

> **Module**: Authentication and access control (JWT, bcrypt, FastAPI dependencies)
> **Backend code**: `backend/core/security.py`, `backend/api/auth.py`, `backend/api/deps.py`, `backend/api/users.py`, `backend/services/auth_service.py`, `backend/services/user_service.py`
> **Status**: Backend implemented and tested. The frontend login and register pages still need to be connected to it.

---

## A. How It Works

```mermaid
sequenceDiagram
    actor User as Browser
    participant API as FastAPI
    participant DB as PostgreSQL (users)

    User->>API: POST /api/auth/login (email, password)
    API->>DB: Find user by email
    API->>API: Check password against the bcrypt hash
    API-->>User: access_token (JWT) + user profile
    User->>API: GET /api/events with "Authorization: Bearer <token>"
    API->>API: Verify signature and expiry, load the user
    API-->>User: 200 with data, or 401 / 403
```

### Roles

| Role | Access |
| :--- | :--- |
| `USER` | Search and view events and venues, register and cancel their own registrations, use the AI assistant |
| `ADMIN` | Everything a user can, plus create, update and cancel events, manage venues, see participant lists, manage users |

Self-registration always creates a `USER`. Admins are created by the seed script or by another admin through `POST /api/users`.

---

## B. Endpoints

| Endpoint | Access | Purpose |
| :--- | :--- | :--- |
| `POST /api/auth/register` | Public | Create a USER account, returns a token |
| `POST /api/auth/login` | Public | Returns a token |
| `GET /api/auth/me` | Logged in | Current user's profile |
| `GET /api/users` | Admin | List and filter users |
| `POST /api/users` | Admin | Create a user with a chosen role |
| `GET /api/users/{id}` | Admin | One user |
| `PATCH /api/users/{id}` | Admin | Change name, role, or active status |

Request and response examples are in [../api/api-contracts.md](../api/api-contracts.md).

---

## C. Configuration

In `backend/.env`:

```ini
JWT_SECRET_KEY=<output of: python -c "import secrets; print(secrets.token_hex(32))">
JWT_ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=1440
```

With `APP_ENV=production` the server refuses to start if the secret is the development placeholder or shorter than 32 characters.

Create the first admin:

```bash
uv run python -m database.seed --admin-email admin@example.com --admin-name "Team Admin"
```

---

## D. Protecting an Endpoint

Import the dependency aliases from `api/deps.py`:

```python
from api.deps import AdminUser, CurrentUser, DbSession

@router.get("/api/registrations/me")
def my_registrations(user: CurrentUser, db: DbSession): ...      # any logged-in user

@router.post("/api/venues")
def create_venue(data: VenueCreate, _admin: AdminUser, db: DbSession): ...   # ADMIN only
```

| Situation | Response |
| :--- | :--- |
| No token, or an invalid or expired token | `401` |
| Token belongs to a deleted user | `401` |
| Account is suspended (`is_active = false`) | `403` |
| Logged in but not an admin on an admin endpoint | `403` |

Inside the chat agent, tools use `require_agent_user()` and `require_agent_admin()` from `agent/context.py` for the same checks.

---

## E. Security Rules

1. **Passwords are never stored or logged in plain text.** They are hashed with bcrypt (cost factor 12) in `core/security.py`.
2. **Password policy**: at least 8 characters, with one uppercase letter, one digit, and one special character. At most 72 bytes, which is the limit of bcrypt.
3. **Secrets stay out of git.** `JWT_SECRET_KEY` lives only in `.env`.
4. **Every token expires.** Tokens without an `exp` claim are rejected.
5. **Login does not reveal which emails exist.** A wrong password and an unknown email give the same `401` message, and an unknown email still costs a password check so the response time is similar.
6. **Admins cannot lock themselves out.** An admin cannot suspend their own account or remove their own admin role.
7. **User changes are audited.** Creating or updating a user writes a row to `audit_logs`.

---

## F. Frontend Integration

The backend is ready for the frontend to use:

1. On login or register, store `access_token` and the `user` object.
2. Send `Authorization: Bearer <access_token>` on every API call.
3. On a `401` response, clear the stored token and send the user to `/login`.
4. Show admin pages only when `user.role === "ADMIN"`. The backend enforces this as well, so hiding a page is for convenience, not security.
5. Read the API address from `NEXT_PUBLIC_API_URL`.

---

## G. Testing

```bash
uv run pytest tests/test_security.py tests/test_auth_service.py tests/test_auth_api.py tests/test_users_api.py
```

In a test, log the client in as any user with the `auth_headers` helper:

```python
from tests.factories import auth_headers, make_user

def test_normal_user_cannot_create_a_venue(client, db_session):
    user = make_user(db_session)
    db_session.commit()
    response = client.post("/api/venues", json={...}, headers=auth_headers(user))
    assert response.status_code == 403
```

---

## H. Git Workflow

- Branches: `feature/auth-<topic>`, for example `feature/auth-frontend-forms`.
- Commits: `feat(auth): add password reset endpoint`.
- A pull request that touches authentication must confirm that no secret is committed and that the auth tests pass.

---

## I. Open Work

- [ ] Connect the login and register pages to the API and store the token.
- [ ] Add route protection in the frontend so logged-out users are sent to `/login`.
- [ ] Show the logged-in user's name in the Navbar and make Logout clear the token.
