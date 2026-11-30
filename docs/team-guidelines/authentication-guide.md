# Authentication & Authorization Developer Onboarding & Contribution Guide

> **Module Role**: Full-Stack Authentication, Identity & Access Control (JWT, Bcrypt, FastAPI OAuth2, Next.js Middleware, React AuthContext)
> **Repository**: `infosys-agentic-ai-event-management-team-b`
> **Target Directories**: `backend/api/auth.py`, `backend/database/db.py`, `frontend/src/app/(auth)/`, `frontend/src/middleware.ts`
> **Status**: **Not Yet Implemented** (Frontend login/register pages are placeholder stubs; backend has no auth endpoints, no JWT issuance, no password hashing, and no users database table)

---

## A. Module Overview

The Authentication & Authorization subsystem provides end-to-end identity management, session security, and role-based access control (RBAC) across the event management platform. This is a **cross-cutting module** spanning the FastAPI backend, the SQLite database layer, and the Next.js frontend.

### Roles & Access Matrix
- **Attendee**: Register for public events, view and cancel own registrations, interact with the AI assistant.
- **Organizer**: Create and edit events, manage venue bookings, view attendee rosters, cancel events.
- **Admin**: Full access across all venues, event management, user administration (`/admin/users`), and agent observability (`/admin/agent-activity`).

```mermaid
sequenceDiagram
    autonumber
    actor User as User / Browser
    participant FE as Next.js Frontend
    participant MW as Next.js Middleware
    participant API as FastAPI Backend (/api/v1/auth)
    participant DB as SQLite (users table)

    User->>FE: Fill credentials on /login
    FE->>API: POST /api/v1/auth/login
    API->>DB: Query user by email
    DB-->>API: Return user record + bcrypt hash
    API->>API: Verify password hash
    API-->>FE: Return JWT access_token + user profile
    FE->>FE: Store token in Cookie/LocalStorage & update AuthContext
    FE->>MW: Navigate to protected /dashboard
    MW->>MW: Verify token existence & decode payload
    MW-->>User: Allow access to /dashboard
```

> [!WARNING]
> **Current Implementation State**: Authentication is **currently unimplemented**. Frontend login and register routes are placeholder text; backend has no token handling or password hashing libraries installed; database has no `users` table. All backend endpoints are currently unauthenticated. This system is **not production-ready**.

---

## B. Folder Ownership & Monorepo Boundaries

As the Authentication developer, your responsibilities span both backend and frontend layers:

```text
backend/
â”œâ”€â”€ api/
â”‚   â”œâ”€â”€ auth.py                            # [NEW - PRIMARY OWNERSHIP] POST /login, POST /register, GET /me
â”‚   â””â”€â”€ chat.py                            # Injects user session into agent turns
â”œâ”€â”€ database/
â”‚   â””â”€â”€ db.py                              # [COLLABORATION WITH DB DEV] DDL & CRUD for users table
â”œâ”€â”€ security/                              # [NEW - PRIMARY OWNERSHIP]
â”‚   â”œâ”€â”€ __init__.py
â”‚   â””â”€â”€ hashing.py                         # Bcrypt hashing and JWT encoding/decoding utilities
â”œâ”€â”€ requirements.txt                       # Adding python-jose and passlib[bcrypt]

frontend/
â”œâ”€â”€ src/
â”‚   â”œâ”€â”€ app/
â”‚   â”‚   â”œâ”€â”€ (auth)/
â”‚   â”‚   â”‚   â”œâ”€â”€ login/page.tsx             # [PRIMARY OWNERSHIP] Login form with email & password
â”‚   â”‚   â”‚   â””â”€â”€ register/page.tsx          # [PRIMARY OWNERSHIP] Registration form with role selector
â”‚   â”‚   â””â”€â”€ (main)/layout.tsx              # Hydrates authenticated user into Navbar profile
â”‚   â”œâ”€â”€ context/
â”‚   â”‚   â””â”€â”€ AuthContext.tsx                # [NEW - PRIMARY OWNERSHIP] React Context managing auth state
â”‚   â”œâ”€â”€ middleware.ts                      # [NEW - PRIMARY OWNERSHIP] Next.js route protection middleware
â”‚   â””â”€â”€ components/layout/Navbar.tsx       # Replaces "Intern User" stub with active user profile
```

---

## C. Prerequisites

Before starting authentication development, ensure familiarity with:
1. **JSON Web Tokens (JWT - RFC 7519)**: Token structure (Header, Payload, Signature), claims (`sub`, `exp`, `role`), symmetric encryption with HMAC-SHA256 (`HS256`).
2. **Cryptographic Password Hashing**: Slow hashing functions, salt generation, bcrypt work factors (cost >= 12), resistance to rainbow table and timing attacks.
3. **FastAPI Security Architecture**: `OAuth2PasswordBearer`, `HTTPBearer`, dependency injection via `Depends(get_current_user)`.
4. **React & Next.js Auth Patterns**: Context API, token persistence (secure httpOnly cookies vs. localStorage), Next.js Edge `middleware.ts` redirects.

---

## D. Initial Setup

### 1. Backend Dependencies Installation
Activate backend virtual environment:
```powershell
cd d:\Projects\infosys-agentic-ai-event-management-team-b\backend
.venv\Scripts\Activate.ps1
```
Add security packages to `requirements.txt`:
```text
python-jose[cryptography]>=3.3.0,<4.0.0
passlib[bcrypt]>=1.7.4,<2.0.0
```
Install them:
```powershell
pip install -r requirements.txt
```

### 2. Configure Backend Authentication Environment
Add security configuration to `backend/.env`:
```ini
# Authentication & JWT Configuration
JWT_SECRET_KEY=generate_a_random_secure_hex_secret_min_32_characters_here
JWT_ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=1440
```
Generate a cryptographically secure key:
```powershell
python -c "import secrets; print(secrets.token_hex(32))"
```

### 3. Frontend Setup
Navigate to `frontend/`:
```powershell
cd d:\Projects\infosys-agentic-ai-event-management-team-b\frontend
npm install
```

---

## E. Development Workflow & Implementation Plan

### Step 1: Database Schema (`backend/database/db.py`)
Add the `users` table DDL to `init_db()`:
```sql
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    email TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    full_name TEXT NOT NULL,
    role TEXT NOT NULL DEFAULT 'attendee' CHECK (role IN ('attendee', 'organizer', 'admin')),
    is_active INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_users_email ON users(lower(email));
```

### Step 2: Hashing and Token Utilities (`backend/security/hashing.py`)
```python
import os
from datetime import datetime, timedelta, timezone
from jose import JWTError, jwt
from passlib.context import CryptContext

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

SECRET_KEY = os.getenv("JWT_SECRET_KEY", "fallback_dev_secret")
ALGORITHM = os.getenv("JWT_ALGORITHM", "HS256")
EXPIRE_MINUTES = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "1440"))

def verify_password(plain_password: str, hashed_password: str) -> bool:
    return pwd_context.verify(plain_password, hashed_password)

def get_password_hash(password: str) -> str:
    return pwd_context.hash(password)

def create_access_token(data: dict, expires_delta: timedelta | None = None) -> str:
    to_encode = data.copy()
    expire = datetime.now(timezone.utc) + (expires_delta or timedelta(minutes=EXPIRE_MINUTES))
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
```

### Step 3: FastAPI Auth Router (`backend/api/auth.py`)
Implement the following endpoints:
- `POST /api/v1/auth/register`: Takes `email`, `password`, `full_name`, `role`. Hashes password with bcrypt, stores user, returns access token.
- `POST /api/v1/auth/login`: Validates credentials, returns JWT `access_token` and user profile.
- `GET /api/v1/auth/me`: Decodes `Authorization: Bearer <token>` and returns the active user record.

```python
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login")

def get_current_user(token: str = Depends(oauth2_scheme)) -> dict:
    # Decode JWT, query database, return user dict
    ...
```

### Step 4: Frontend AuthContext (`frontend/src/context/AuthContext.tsx`)
Create a React Context that wraps the application:
```tsx
"use client";
import React, { createContext, useContext, useState, useEffect } from "react";

interface User {
  id: number;
  email: string;
  full_name: string;
  role: "attendee" | "organizer" | "admin";
}

interface AuthContextType {
  user: User | null;
  token: string | null;
  login: (token: string, user: User) => void;
  logout: () => void;
  isLoading: boolean;
}

const AuthContext = createContext<AuthContextType | undefined>(undefined);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [token, setToken] = useState<string | null>(null);
  const [isLoading, setIsLoading] = useState(true);

  // Load token from cookie/localStorage on mount and fetch user profile
  ...
}

export const useAuth = () => {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used within AuthProvider");
  return ctx;
};
```

### Step 5: Route Protection (`frontend/src/middleware.ts`)
Protect `/(main)/*` routes and redirect unauthorized traffic:
```typescript
import { NextResponse } from "next/server";
import type { NextRequest } from "next/server";

export function middleware(request: NextRequest) {
  const token = request.cookies.get("auth_token")?.value;
  const isAuthPage = request.nextUrl.pathname.startsWith("/login") || request.nextUrl.pathname.startsWith("/register");

  if (!token && !isAuthPage) {
    return NextResponse.redirect(new URL("/login", request.url));
  }
  if (token && isAuthPage) {
    return NextResponse.redirect(new URL("/dashboard", request.url));
  }
  return NextResponse.next();
}

export const config = {
  matcher: ["/((?!api|_next/static|_next/image|favicon.ico).*)"],
};
```

---

## F. Security Requirements & Best Practices

> [!CAUTION]
> Adhere strictly to these non-negotiable security rules:
> 1. **Never store plaintext passwords**: Passwords must always be hashed via bcrypt with minimum 12 rounds before writing to SQLite.
> 2. **Never commit secrets**: `JWT_SECRET_KEY` must never be hardcoded into git. Use environment variables.
> 3. **Token Expiration**: All issued JWT tokens must contain an `exp` claim (default 24 hours).
> 4. **Timing Attack Protection**: Look up users using parameterized queries and run password verification even if user does not exist (dummy hash verification) to prevent user enumeration via timing discrepancies.
> 5. **Password Policy**: Require minimum 8 characters, at least one uppercase letter, one digit, and one special symbol during registration.

---

## G. Testing

### 1. Backend Security Tests
Create `backend/tests/test_auth.py`:
- Test successful user registration.
- Test duplicate email registration (assert HTTP 409 or 400).
- Test login with valid credentials (assert JWT format).
- Test login with incorrect password (assert HTTP 401 Unauthorized).
- Test protected endpoint with missing token (assert HTTP 401).
- Test role validation (e.g. attendee trying to access admin endpoint).

Run tests:
```powershell
cd d:\Projects\infosys-agentic-ai-event-management-team-b\backend
pytest -v tests/test_auth.py
```

### 2. Frontend Auth Flow Verification
- Navigate to `http://localhost:3000/dashboard` while logged out -> verify automatic redirect to `/login`.
- Register a new account -> verify redirect to `/dashboard` and updated Navbar profile (`Intern User` replaced with user's actual name).
- Click `Logout` in Navbar -> verify session destruction and redirect to `/login`.

---

## H. Git Contribution Workflow

### 1. Branch Naming Convention
- `feature/auth-backend-jwt`
- `feature/auth-frontend-forms`
- `feature/auth-middleware`
- `feature/auth-rbac-guard`

### 2. Commit Message Standards
- `feat(auth): add users table and bcrypt password hashing utilities`
- `feat(auth): implement /api/v1/auth/register and /login endpoints`
- `feat(auth): create AuthContext and Next.js route protection middleware`
- `security(auth): enforce password complexity validation on registration`

### 3. Pull Request Requirements
- Security checklist included in PR description.
- Demonstration of both backend token generation and frontend form submission.
- Confirmation that no secrets or API keys are committed in diffs.

---

## I. Authentication Completion Checklist

- [ ] Add `python-jose[cryptography]` and `passlib[bcrypt]` to `requirements.txt`.
- [ ] Implement `users` table DDL and query helpers in `backend/database/db.py`.
- [ ] Create `backend/security/hashing.py` with bcrypt hashing and JWT token generator.
- [ ] Implement `backend/api/auth.py` router with register, login, and me endpoints.
- [ ] Mount auth router in FastAPI application (`api/chat.py`).
- [ ] Build React form UI in `frontend/src/app/(auth)/login/page.tsx`.
- [ ] Build React form UI in `frontend/src/app/(auth)/register/page.tsx`.
- [ ] Implement `frontend/src/context/AuthContext.tsx` with session storage.
- [ ] Create `frontend/src/middleware.ts` for route protection.
- [ ] Update `Navbar.tsx` to display active user's full name and handle logout.
- [ ] Write pytest unit tests covering registration, login, and token validation.
