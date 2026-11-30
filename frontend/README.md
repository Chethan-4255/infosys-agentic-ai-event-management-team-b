# 💻 EventAI Portal — Frontend Web Application

[![Next.js](https://img.shields.io/badge/Next.js-16.4.6-black.svg?logo=next.js)](https://nextjs.org/)
[![React](https://img.shields.io/badge/React-19.3.0-blue.svg?logo=react)](https://react.dev/)
[![Tailwind CSS](https://img.shields.io/badge/Tailwind_CSS-v4.3.3-38B2AC.svg?logo=tailwind-css)](https://tailwindcss.com/)
[![TypeScript](https://img.shields.io/badge/TypeScript-5.x-blue.svg?logo=typescript)](https://www.typescriptlang.org/)
[![Lucide Icons](https://img.shields.io/badge/Lucide_Icons-1.77.0-F56565.svg)](https://lucide.dev/)

Welcome to the **EventAI Portal** frontend web application. This project is built using **Next.js 16 (App Router)**, **React 19**, **TypeScript**, and **Tailwind CSS v4**. It serves as the primary user and administrator interface for the Smart Event Management System developed under the Infosys Springboard AI Internship.

> [!NOTE]
> **Implementation Note**: The `main` branch currently contains the complete responsive **App Shell** (Navbar, Sidebar, responsive layouts, route scaffolding). Feature branches contain richer interactive UI views that are in the process of being reviewed and merged.

---

## Table of Contents

- [Quick Start](#quick-start)
- [Available Scripts](#available-scripts)
- [Project Structure](#project-structure)
- [Component Inventory](#component-inventory)
- [Route Map](#route-map)
- [Styling Approach (Tailwind CSS v4)](#styling-approach-tailwind-css-v4)
- [Developer Guide: Adding Pages & Components](#developer-guide-adding-pages--components)
- [Backend Integration Plan](#backend-integration-plan)

---

## Quick Start

### 1. Prerequisites
- **Node.js**: `v18.18.0` or higher (Recommended: Node.js `20.x`)
- **npm**: `v9.x` or higher

### 2. Installation
Navigate into the `frontend/` directory from the repository root:
```bash
cd frontend
npm install
```

### 3. Launch Development Server
```bash
npm run dev
```

Open [http://localhost:3000](http://localhost:3000) in your browser. The application will automatically route you to `/dashboard`.

---

## Available Scripts

In the `frontend/` directory, you can run the following npm scripts:

| Script | Command | Purpose |
| :--- | :--- | :--- |
| `dev` | `next dev` | Starts the Next.js development server with hot module reloading (HMR) |
| `build` | `next build` | Compiles the production build, checks TypeScript types, and creates optimized bundles |
| `start` | `next start` | Runs the compiled production server |
| `lint` | `eslint` | Runs ESLint across the codebase using Next.js 16 recommended rules |

---

## Project Structure

```text
frontend/
├── public/                    # Static assets
│   ├── file.svg
│   ├── globe.svg
│   ├── next.svg
│   ├── vercel.svg
│   └── window.svg
├── src/
│   ├── app/
│   │   ├── (auth)/            # Route group: Authentication (unauthenticated layout)
│   │   │   ├── login/
│   │   │   │   └── page.tsx   # Login page
│   │   │   └── register/
│   │   │       └── page.tsx   # Registration page
│   │   ├── (main)/            # Route group: Authenticated App Shell layout
│   │   │   ├── admin/
│   │   │   │   ├── agent-activity/
│   │   │   │   │   └── page.tsx  # Observability dashboard
│   │   │   │   └── users/
│   │   │   │       └── page.tsx  # User management table
│   │   │   ├── ai-assistant/
│   │   │   │   └── page.tsx      # Conversational Agentic AI Assistant
│   │   │   ├── dashboard/
│   │   │   │   └── page.tsx      # Main events & analytics dashboard
│   │   │   ├── events/
│   │   │   │   ├── [id]/
│   │   │   │   │   └── page.tsx  # Event detail, capacity & registration modal
│   │   │   │   └── page.tsx      # Events directory with search & filters
│   │   │   ├── registrations/
│   │   │   │   └── page.tsx      # Attendee tickets and QR passes
│   │   │   ├── venues/
│   │   │   │   └── page.tsx      # Venue directory and availability calendar
│   │   │   └── layout.tsx        # App Shell wrapper (Navbar + Sidebar + Content)
│   │   ├── globals.css        # Tailwind CSS v4 entry point
│   │   ├── layout.tsx         # Root HTML layout with Geist typography
│   │   └── page.tsx           # Entry redirect (redirects / to /dashboard)
│   └── components/
│       └── layout/
│           ├── Navbar.tsx     # Top application bar
│           └── Sidebar.tsx    # Responsive navigation drawer
├── eslint.config.mjs          # ESLint configuration
├── next.config.ts             # Next.js configuration
├── package.json               # Frontend dependencies & scripts
├── README.md                  # This documentation file
└── tsconfig.json              # TypeScript compiler configuration
```

---

## Component Inventory

### 1. `Navbar.tsx` (`src/components/layout/Navbar.tsx`)
- **Type**: Client Component (`"use client"`)
- **Branding**: Displays the "EventAI Portal" title with the `Calendar` icon.
- **Mobile Menu Trigger**: Hamburger button that triggers the mobile drawer via `onMenuClick` callback.
- **User Profile Chip**: Renders the current logged-in user identifier (`"Intern User"`).
- **Logout Action**: Link to `/login` with hover state highlights.

### 2. `Sidebar.tsx` (`src/components/layout/Sidebar.tsx`)
- **Type**: Client Component (`"use client"`)
- **Navigation Groups**:
  - **Main Menu**: Dashboard (`/dashboard`), Events (`/events`), Venues (`/venues`), My Registrations (`/registrations`), AI Assistant (`/ai-assistant`).
  - **Admin & Observability**: Manage Users (`/admin/users`), Agent Activity (`/admin/agent-activity`).
- **Active Route Highlighting**: Automatically detects active routes or sub-routes (e.g. `/events/1`) using `usePathname()` and highlights them in Indigo (`bg-indigo-600 text-white`).
- **Responsive Drawer**: Translates off-screen on mobile devices (`-translate-x-full`) with a dark backdrop overlay (`bg-slate-900/50`), switching to static desktop layout on `lg` breakpoints.

### 3. `MainLayout.tsx` (`src/app/(main)/layout.tsx`)
- **Type**: Client Component (`"use client"`)
- **State**: Manages `sidebarOpen` boolean state to coordinate mobile drawer visibility between `Navbar` and `Sidebar`.
- **Layout Grid**: Flex container with full viewport height (`min-h-screen`) and Slate background (`bg-slate-50`).

---

## Route Map

| Path | Route Group | Description | Status on `main` |
| :--- | :--- | :--- | :---: |
| `/` | Root | Automatically redirects to `/dashboard` | ✅ Implemented |
| `/login` | `(auth)` | User login page | 🔄 Stub (branch active) |
| `/register` | `(auth)` | User sign-up page | 🔄 Stub (branch active) |
| `/dashboard` | `(main)` | Metrics, upcoming events, quick actions | 🔄 Stub (branch active) |
| `/events` | `(main)` | Searchable events directory with filters | 🔄 Stub (branch active) |
| `/events/[id]` | `(main)` | Dynamic event details, venue specs, booking | 🔄 Stub (branch active) |
| `/venues` | `(main)` | Venue catalog and room specs | 🔄 Stub (branch active) |
| `/registrations`| `(main)` | Attendee ticket management and cancellations | 🔄 Stub (branch active) |
| `/ai-assistant` | `(main)` | Conversational chat interface to LangGraph agent | 🔄 Stub (branch active) |
| `/admin/users` | `(main)` | User administration and role assignment | 🔄 Stub (branch active) |
| `/admin/agent-activity` | `(main)` | Agent trace logs, tool executions, latencies | 🔄 Stub (branch active) |

---

## Styling Approach (Tailwind CSS v4)

This project uses the modern **Tailwind CSS v4** engine.

Key characteristics:
1. **No `tailwind.config.js` required**: Configuration is handled directly via CSS in Tailwind v4.
2. **Simplified CSS Entry**: `src/app/globals.css` consists simply of:
   ```css
   @import "tailwindcss";
   ```
3. **Turbopack Integration**: Powered by `@tailwindcss/turbopack` (`4.3.3`) for fast incremental compilations during development.
4. **Color Palette**: Standardizes on Slate (`bg-slate-50`, `border-slate-200`, `text-slate-700`) for neutral surfaces, and Indigo (`bg-indigo-600`, `text-indigo-600`) for primary actions and active links.

---

## Developer Guide: Adding Pages & Components

### 1. Adding a New Page to the Main Portal
Create a folder inside `src/app/(main)/` containing a `page.tsx`:
```tsx
// src/app/(main)/reports/page.tsx
export default function ReportsPage() {
  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold text-slate-900">Event Reports</h1>
      <p className="text-slate-600">Export event summaries and attendance metrics.</p>
    </div>
  );
}
```

Then add the link to `navGroups` in `src/components/layout/Sidebar.tsx` to display it in the navigation.

### 2. Client Components vs Server Components
- By default in Next.js 16 App Router, all components inside `src/app/` are **React Server Components (RSC)**.
- If your component uses interactive React hooks (`useState`, `useEffect`, `usePathname`, event listeners), add the directive at the very top of the file:
  ```tsx
  "use client";
  ```

---

## Backend Integration Plan

The frontend will communicate with the FastAPI backend (`http://localhost:8000`):

1. **AI Assistant (`/ai-assistant`)**:
   - `POST http://localhost:8000/api/chat`
   - Payload: `{ "message": text, "session_id": sessionId }`
   - Renders structured `AgentResponse` cards (intent, action badges, follow-up buttons).
2. **Health Indicator**:
   - Polling `GET http://localhost:8000/health` on initial load to show backend connection status.
3. **RESTful Data Fetching**:
   - Future integration with direct REST endpoints (`/api/v1/events`, `/api/v1/venues`) using standard `fetch()` or SWR / TanStack Query.
