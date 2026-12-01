# Frontend Developer Onboarding & Contribution Guide

> **Module Role**: Frontend Development (Next.js 16 App Router, React 19, TypeScript, Tailwind CSS v4, Lucide Icons)
> **Repository**: `infosys-agentic-ai-event-management-team-b`
> **Target Directory**: `frontend/`
> **Status**: **In Development** (App shell and navigation layout implemented; all 11 content pages are placeholder stubs awaiting implementation; API integration not yet connected)

---

## A. Module Overview

The frontend is a single-page / server-rendered hybrid application built on the **Next.js 16 App Router** and **React 19**, written in strict **TypeScript** and styled with **Tailwind CSS v4**. It serves as the primary user interface for event organizers, attendees, and system administrators interacting with the AI-powered event management platform.

### Key Capabilities & Scope
- **App Shell & Layout**: Persistent responsive layout featuring a sticky top navigation bar (`Navbar.tsx`) with branding (`EventAI Portal`), user profile avatar, and logout trigger, alongside a collapsible sidebar (`Sidebar.tsx`) with mobile drawer support.
- **Route Groups**:
  - `(auth)`: Public entry points for authentication (`/login`, `/register`).
  - `(main)`: Authenticated portal views wrapped in `MainLayout` (`/dashboard`, `/events`, `/events/[id]`, `/venues`, `/registrations`, `/ai-assistant`, `/admin/users`, `/admin/agent-activity`).
- **Interactive AI Assistant**: Dedicated chat interface connecting to the FastAPI backend agent (`POST /api/chat`) with session memory, tool call observability traces, and structured response cards.
- **Admin & Observability**: Real-time inspection dashboards for system user rosters and LangGraph agent execution traces.

> [!WARNING]
> **Current Implementation State**: The shared app shell (`Navbar` and `Sidebar`) is implemented in `frontend/src/components/layout/`. However, **all 11 route content pages** (`page.tsx` files across `(auth)` and `(main)`) are currently **placeholder stubs**. Unmerged feature branches contain in-progress implementations, but the `main` branch does not have working UI logic, state management, or API integrations yet. This project is **not production-ready**.

---

## B. Folder Ownership & Monorepo Boundaries

As the Frontend developer, your primary domain is the `frontend/` directory. You should not modify backend Python modules directly; coordinate contract updates with the backend and auth team members instead.

```text
frontend/
â”œâ”€â”€ public/                                # Static assets served from root
â”‚   â”œâ”€â”€ file.svg
â”‚   â”œâ”€â”€ globe.svg
â”‚   â”œâ”€â”€ next.svg
â”‚   â”œâ”€â”€ vercel.svg
â”‚   â””â”€â”€ window.svg
â”œâ”€â”€ src/
â”‚   â”œâ”€â”€ app/                               # Next.js 16 App Router hierarchy
â”‚   â”‚   â”œâ”€â”€ (auth)/                        # Authentication route group (no sidebar layout)
â”‚   â”‚   â”‚   â”œâ”€â”€ login/page.tsx             # [STUB] User login form
â”‚   â”‚   â”‚   â””â”€â”€ register/page.tsx          # [STUB] User registration form
â”‚   â”‚   â”œâ”€â”€ (main)/                        # Portal route group (wrapped with MainLayout)
â”‚   â”‚   â”‚   â”œâ”€â”€ layout.tsx                 # [IMPLEMENTED] Client layout rendering Navbar + Sidebar + children
â”‚   â”‚   â”‚   â”œâ”€â”€ dashboard/page.tsx         # [STUB] Metrics, upcoming events, quick shortcuts
â”‚   â”‚   â”‚   â”œâ”€â”€ events/                    # Events catalog
â”‚   â”‚   â”‚   â”‚   â”œâ”€â”€ page.tsx               # [STUB] Searchable/filterable events grid
â”‚   â”‚   â”‚   â”‚   â””â”€â”€ [id]/page.tsx          # [STUB] Event detail, schedule, registration modal
â”‚   â”‚   â”‚   â”œâ”€â”€ venues/page.tsx            # [STUB] Venue directory & real-time availability cards
â”‚   â”‚   â”‚   â”œâ”€â”€ registrations/page.tsx     # [STUB] User's confirmed tickets and cancellation actions
â”‚   â”‚   â”‚   â”œâ”€â”€ ai-assistant/page.tsx      # [STUB] Conversational AI chat with tool log drawer
â”‚   â”‚   â”‚   â””â”€â”€ admin/
â”‚   â”‚   â”‚       â”œâ”€â”€ users/page.tsx         # [STUB] User management table & role assignment
â”‚   â”‚   â”‚       â””â”€â”€ agent-activity/page.tsx# [STUB] Agent execution traces & token metrics
â”‚   â”‚   â”œâ”€â”€ globals.css                    # Tailwind CSS v4 entry point (@import "tailwindcss";)
â”‚   â”‚   â”œâ”€â”€ layout.tsx                     # Root HTML document wrapper with font definitions
â”‚   â”‚   â””â”€â”€ page.tsx                       # Root redirect (redirects to /dashboard)
â”‚   â””â”€â”€ components/                        # Reusable React components
â”‚       â”œâ”€â”€ layout/
â”‚       â”‚   â”œâ”€â”€ Navbar.tsx                 # [IMPLEMENTED] Top navigation bar with branding & profile
â”‚       â”‚   â””â”€â”€ Sidebar.tsx                # [IMPLEMENTED] Collapsible navigation sidebar with routes
â”‚       â”œâ”€â”€ events/                        # [PLANNED] EventCard, EventFilters, EventFormModal
â”‚       â”œâ”€â”€ venues/                        # [PLANNED] VenueCard, VenueAvailabilityPicker
â”‚       â”œâ”€â”€ registrations/                 # [PLANNED] TicketBadge, RegistrationCard
â”‚       â”œâ”€â”€ chat/                          # [PLANNED] ChatWindow, MessageBubble, TraceAccordion
â”‚       â””â”€â”€ ui/                            # [PLANNED] Button, Input, Modal, Table, Badge, Skeleton
â”œâ”€â”€ next.config.ts                         # Next.js configuration
â”œâ”€â”€ package.json                           # Dependencies and build scripts
â”œâ”€â”€ postcss.config.mjs                     # PostCSS config (Tailwind v4 integration)
â””â”€â”€ tsconfig.json                          # TypeScript configuration
```

---

## C. Prerequisites

Before starting development on the frontend, ensure your environment meets the following requirements:

1. **Runtime & Package Manager**:
   - **Node.js**: `v18.18.0` or higher (Node.js 20 LTS recommended). Verify with `node -v`.
   - **npm**: `v9.0.0` or higher (bundled with Node.js). Verify with `npm -v`.
2. **Technical Knowledge**:
   - **Next.js 16 App Router**: Server Components vs. Client Components (`"use client"` directive), Route Groups (directories wrapped in parentheses like `(main)`), Dynamic Segments (`[id]`), Layout Nesting.
   - **React 19**: React hooks (`useState`, `useEffect`, `useCallback`, `useTransition`), form handling, context providers.
   - **Tailwind CSS v4**: Utility-first CSS, modern CSS `@import "tailwindcss";` syntax, flexbox, grid, color palettes (`indigo-*`, `slate-*`).
   - **TypeScript 5**: Strict interface definitions, discriminated unions, generic API response typing.
   - **Lucide React**: Modern icon set used across navigation and actionable buttons.

---

## D. Initial Setup

Follow these exact steps from your terminal to clone, configure, and launch the frontend locally.

### 1. Navigate to the Frontend Directory
```powershell
cd d:\Projects\infosys-agentic-ai-event-management-team-b\frontend
```

### 2. Install Node Dependencies
```powershell
npm install
```
This installs core dependencies:
- `next@16.4.6`
- `react@19.3.0` & `react-dom@19.3.0`
- `lucide-react@^1.77.0`
- `@tailwindcss/turbopack@4.3.3` & `tailwindcss@4.3.3`
- `typescript@^5`

### 3. Configure Environment Variables
Create a `.env.local` file inside `frontend/` to point to the backend API:
```ini
# frontend/.env.local
NEXT_PUBLIC_API_URL=http://localhost:8000
```

> [!NOTE]
> All client-side environment variables in Next.js must be prefixed with `NEXT_PUBLIC_` to be accessible inside browser-rendered components.

### 4. Start the Development Server
```powershell
npm run dev
```
Open your browser and navigate to `http://localhost:3000`. The root URL (`/`) will automatically redirect to `http://localhost:3000/dashboard` where you will see the active `MainLayout` shell with the stubbed dashboard content.

---

## E. Development Workflow

### 1. Creating Content Pages in Route Groups
When implementing a stubbed page or adding a sub-route:
- **Main Portal Pages**: Place inside `frontend/src/app/(main)/<route-name>/page.tsx`. These pages automatically inherit the `Navbar` and `Sidebar` from `(main)/layout.tsx`.
- **Auth Pages**: Place inside `frontend/src/app/(auth)/<route-name>/page.tsx`. These pages do not display the sidebar and use dedicated centered card layouts.
- **Dynamic Routes**: Use folder bracket syntax, e.g., `frontend/src/app/(main)/events/[id]/page.tsx`. In Next.js 16, unwrapping `params` is asynchronous:
  ```tsx
  // Example for Next.js 16 App Router dynamic segment
  interface PageProps {
    params: Promise<{ id: string }>;
  }

  export default async function EventDetailPage({ params }: PageProps) {
    const { id } = await params;
    return <div>Event ID: {id}</div>;
  }
  ```

### 2. Creating Reusable Components
Group reusable UI components in `frontend/src/components/`:
- Never put monolithic UI logic directly inside `page.tsx`. Decompose into focused component files:
  - `src/components/events/EventCard.tsx`: Displays event title, date, venue badge, seats left.
  - `src/components/events/EventFilters.tsx`: Search bar, category pill buttons, date range selector.
  - `src/components/chat/MessageBubble.tsx`: Formats user questions and AI responses with sources.
  - `src/components/chat/ExecutionTraceDrawer.tsx`: Collapsible accordion showing tool latency.

### 3. Working with Tailwind CSS v4 & Styling Guidelines
- The design system adheres to clean Slate neutrals and Indigo primary accents:
  - **Backgrounds**: `bg-slate-50` (page), `bg-white` (card / navbar / sidebar)
  - **Borders**: `border-slate-200`
  - **Typography**: `text-slate-900` (headings), `text-slate-600` (body), `text-slate-400` (captions)
  - **Brand & Action**: `bg-indigo-600` (buttons/active nav), `text-indigo-600` (links/icons), `hover:bg-indigo-700`
  - **Badges**: Scheduled (`bg-emerald-50 text-emerald-700 border-emerald-200`), Cancelled (`bg-rose-50 text-rose-700 border-rose-200`)
- Use responsive utility modifiers (`sm:`, `md:`, `lg:`, `xl:`) to ensure tablet and mobile compatibility.

### 4. Icons with Lucide React
Import icons individually to allow tree-shaking:
```tsx
import { Calendar, MapPin, Users, Ticket, Bot, CheckCircle, AlertCircle } from "lucide-react";

<Calendar className="h-5 w-5 text-indigo-600" />
```

---

## F. Integration Guidelines (Connecting to Backend)

The backend service runs at `http://localhost:8000` (FastAPI).

### 1. Integrating the AI Assistant (`POST /api/chat`)
The AI Assistant page (`src/app/(main)/ai-assistant/page.tsx`) must send conversation requests to the backend agent:

- **Endpoint**: `POST http://localhost:8000/api/chat`
- **Request Payload Interface**:
  ```typescript
  interface ChatRequest {
    message: string;
    session_id?: string; // UUID v4 persisted in localStorage or React state
  }
  ```
- **Response Payload Interface**:
  ```typescript
  interface AgentResponse {
    answer: string;
    intent: "event_management" | "venue_check" | "registration" | "rag_qa" | "general" | "clarification" | "error";
    actions_taken: string[];
    data: Record<string, any> | Array<any> | null;
    sources: string[];
    follow_up_questions: string[];
  }

  interface ChatResponse {
    session_id: string;
    response: AgentResponse;
    execution_logs: Array<{
      node: string;
      status?: string;
      tool?: string;
      duration_ms?: number;
      error?: string;
    }>;
    timestamp: string;
  }
  ```

> [!IMPORTANT]
> **Login required**: `POST /api/chat` needs the header `Authorization: Bearer <access_token>`. Without it the backend returns `401`.
>
> **CORS**: The backend accepts browser requests from `http://localhost:3000` and `http://127.0.0.1:3000`. Other origins are added through `CORS_ORIGINS` in `backend/.env`.

### 2. REST Endpoints
Every endpoint below is implemented. Request and response shapes are in `docs/api/api-contracts.md`. Read the backend address from `NEXT_PUBLIC_API_URL` and keep the calls in one client module (for example `src/lib/api.ts`).

**Login flow**
1. `POST /api/auth/login` (or `/api/auth/register`) returns `access_token` and a `user` object with `role` (`ADMIN` or `USER`).
2. Store the token and send it as `Authorization: Bearer <access_token>` on every other call.
3. On a `401` response, clear the token and go to `/login`.

| Page | Endpoints |
| :--- | :--- |
| `/login`, `/register` | `POST /api/auth/login`, `POST /api/auth/register`, `GET /api/auth/me` |
| `/events` | `GET /api/events` with `query`, `category`, `status`, `start_date`, `end_date`, `limit` |
| `/events/[id]` | `GET /api/events/{id}`, `POST /api/events/{id}/register`, `DELETE /api/events/{id}/register` |
| `/venues` | `GET /api/venues`, `GET /api/venues/availability`, `GET /api/venues/{id}/availability` |
| `/registrations` | `GET /api/registrations/me`, `DELETE /api/events/{id}/register` |
| `/ai-assistant` | `POST /api/chat` |
| `/admin/users` | `GET /api/users`, `POST /api/users`, `PATCH /api/users/{id}` |
| Admin event and venue forms | `POST`, `PUT`, `DELETE /api/events/{id}`, `POST`, `PUT /api/venues/{id}`, `GET /api/events/{id}/registrations` |

Errors come back as `{"detail": "message"}` with status `400`, `401`, `403`, `404`, or `409`. Field validation errors use status `422` with a `details` list. Show `detail` to the user.

---

## G. Testing & Quality Verification

Run these validation commands from `frontend/` before pushing code or submitting a PR:

### 1. Build Verification (TypeScript & Next.js Type Check)
```powershell
npm run build
```
This compiles all pages and verifies that:
- All React imports and hooks follow Next.js 16 rules.
- Dynamic route `params` are correctly typed as `Promise`.
- No broken internal links or invalid CSS utilities exist.

### 2. Code Linting (ESLint)
```powershell
npm run lint
```
Checks for unused variables, missing dependency arrays in `useEffect`, and accessibility violations.

### 3. Responsive UI Checklist
- [ ] **Desktop (>= 1024px)**: Sidebar is static, visible, and occupies `w-64`.
- [ ] **Mobile (< 1024px)**: Sidebar is hidden by default. Clicking the Hamburger icon in `Navbar` opens the drawer with dark backdrop overlay. Clicking `X` or outside closes the drawer.
- [ ] **Active Link**: Current route is highlighted with `bg-indigo-600 text-white` in `Sidebar`.

---

## H. Git Contribution Workflow

All frontend contributions must adhere to clean branching and conventional commit standards.

### 1. Branch Naming Convention
Create feature branches from up-to-date `main`:
- `feature/frontend-events-catalog`
- `feature/frontend-event-details`
- `feature/frontend-chat-ui`
- `feature/frontend-venues-page`
- `feature/frontend-auth-forms`

```powershell
git checkout main
git pull origin main
git checkout -b feature/frontend-events-catalog
```

### 2. Commit Message Standards
Prefix all frontend commits with `feat(frontend):`, `fix(frontend):`, `style(frontend):`, or `chore(frontend):`:
- `feat(frontend): implement events search and category filter cards`
- `feat(frontend): build ai-assistant chat bubble and trace viewer`
- `fix(frontend): resolve mobile drawer scroll lock on sidebar open`
- `style(frontend): refine ticket badge color scheme for cancelled status`

### 3. Pull Request Requirements
- PR title: `feat(frontend): <brief description>`
- Include description of components built, screenshots of UI across desktop and mobile, and confirmation that `npm run build` passes with zero errors.

---

## I. Frontend Completion Checklist

Use this checklist to track your onboarding and development deliverables:

- [ ] Complete local environment setup (`npm install`, verify `npm run dev` at port 3000).
- [ ] Configure `frontend/.env.local` with `NEXT_PUBLIC_API_URL=http://localhost:8000`.
- [ ] Implement `src/app/(main)/events/page.tsx` (events catalog grid with category filters and search).
- [ ] Implement `src/app/(main)/events/[id]/page.tsx` (event details, venue info, registration trigger).
- [ ] Implement `src/app/(main)/venues/page.tsx` (venue cards, amenities chips, capacity badges).
- [ ] Implement `src/app/(main)/registrations/page.tsx` (active tickets list with cancel action).
- [ ] Implement `src/app/(main)/ai-assistant/page.tsx` (multi-turn chat UI, markdown rendering, tool logs).
- [ ] Implement `src/app/(main)/dashboard/page.tsx` (quick metric counters, upcoming events carousel).
- [ ] Implement `src/app/(main)/admin/users/page.tsx` & `admin/agent-activity/page.tsx` stubs.
- [ ] Coordinate with Auth developer to build `(auth)/login` and `(auth)/register` forms.
- [ ] Ensure `npm run build` and `npm run lint` succeed with 0 errors.
