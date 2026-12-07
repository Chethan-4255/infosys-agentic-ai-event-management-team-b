# EventAI frontend

The web app for the Smart Event Management System (Infosys Springboard internship, Team B).
Built with **Next.js 16 (App Router)**, **React 19**, **TypeScript** and **Tailwind CSS v4**.

The site has two separate parts:

- **The public site.** Anyone can browse events and venues without an account. A visitor is asked to log in or sign up only when they register for an event. Some events are free; others offer ticket types such as Standard or VIP, each with its own price, and the visitor picks one when registering. The site takes no payments.
- **The host console**, under `/admin`. It has its own log in page and only accepts accounts with the `ADMIN` role. Hosts create, change and cancel events and manage users here.

**The AI assistant** is on every page: a box near the top of the home page and a button in the bottom-right corner. It is an agent that runs tools (search events, check a venue, register, create an event) and every reply lists the tools it ran. See [The assistant](#the-assistant).

Every page reads from the backend API. Nothing is sample data, so the backend has to be running. See [Talking to the backend](#talking-to-the-backend).

---

## Quick start

You need Node.js 20 or newer.

```bash
cd frontend
npm install
npm run dev
```

Open http://localhost:3000. The site needs the backend on http://localhost:8000 (see `backend/README.md`). To use another address, put it in `frontend/.env.local`:

```bash
NEXT_PUBLIC_API_URL=http://localhost:8000/api
```

Sign up on `/register` to get an attendee account. A host account is made by seeding the backend with `SEED_ADMIN_EMAIL` and `SEED_ADMIN_PASSWORD`, or by an existing host on `/admin/users`.

| Script | What it does |
| :--- | :--- |
| `npm run dev` | Starts the development server |
| `npm run build` | Type-checks and builds for production |
| `npm run start` | Runs the production build |
| `npm run lint` | Runs ESLint |

---

## Routes

| Path | Who can open it | What it shows |
| :--- | :--- | :--- |
| `/` | Everyone | Home page: the assistant box, upcoming events, the map of India with a dot per city, how registration works, the team |
| `/events` | Everyone | All events with search, filters (type, city, upcoming or past) and sorting |
| `/events/[id]` | Everyone | Event details and the registration box |
| `/venues` | Everyone | Venues, filtered by state or name (`/venues?state=Kerala`) |
| `/login`, `/register` | Everyone | Attendee log in and sign up. `?next=/events/1` returns the person to that page afterwards |
| `/registrations` | Logged-in users | The person's registrations, with cancel |
| `/admin/login` | Everyone | Host log in |
| `/admin` | Hosts (`ADMIN`) | Overview of events and registrations |
| `/admin/events` | Hosts | Event list with search and filters; create an event, with a picture upload |
| `/admin/events/[id]` | Hosts | One event: change every detail, see who registered, manage its own policies, cancel it |
| `/admin/venues` | Hosts | Venues: add, change, open or close, and manage each venue's policies. Each venue is placed on the map from its address |
| `/admin/policies` | Hosts | Every policy (site-wide, venue and event), with a filter: add (typed or from a .txt/.md file), read, change, delete |
| `/admin/users` | Hosts | User accounts: add, change role, suspend |
| `/admin/agent-activity` | Hosts | Every message sent to the assistant and the tools it ran |

Registering works like this: the registration box on an event page shows "Log in to register" to a visitor. After they log in or sign up they land back on the same event and can register. A user gets one seat per event, the rule the backend enforces. The same thing can be done by telling the assistant.

---

## Project structure

```text
frontend/src/
├── app/
│   ├── layout.tsx              Root layout: fonts, the auth provider and the chat provider
│   ├── globals.css             Design tokens and the shared component classes
│   ├── (site)/                 Public site: top navigation bar, footer, assistant
│   │   ├── layout.tsx
│   │   ├── page.tsx            Home
│   │   ├── events/             Event list and event details
│   │   ├── venues/
│   │   └── registrations/      Needs a logged-in user
│   ├── (auth)/                 Log in and sign up
│   └── admin/
│       ├── login/              Host log in
│       └── (console)/          Host console pages, behind the ADMIN check
├── components/
│   ├── site/                   SiteHeader, SiteFooter, ChatWidget, ToolSteps
│   ├── home/                   AssistantSection, IndiaExplorer and IndiaMap (the map), TeamSection
│   ├── events/                 EventCard, EventDetail, RegistrationPanel
│   ├── venues/                 VenueCard
│   ├── ui/                     Photo (every picture on the site goes through it), GitHubMark
│   └── admin/                  AdminShell (side navigation and the access check)
├── context/                    AuthContext (the logged-in user, kept in localStorage), ChatContext (the conversation)
├── lib/                        format.ts, validate.ts, useLoad.ts
├── services/                   Every call to the API
├── data/                       City coordinates and the state shapes for the map
└── types/                      Shared TypeScript types

frontend/public/images/         Pictures that ship with the site
├── hero.webp, host.webp, auth.webp
├── events/                     Pictures used by the events the backend seeds
└── venues/                     Six pictures shared out among the venues
```

Folders in brackets, such as `(site)`, are route groups. They give pages a shared layout without adding anything to the URL.

---

## Styling

All colours, corner sizes and fonts are defined once, as tokens, at the top of `src/app/globals.css`:

- **Colours:** `ink` (text), `paper` (page background), `surface` (cards), `line` (borders), `accent` (the one action colour), plus `ok`, `warn` and `danger` for states. Use them as Tailwind classes: `bg-paper`, `text-ink-2`, `border-line`.
- **Corners:** `rounded-control` (8px, buttons and fields), `rounded-panel` (12px), `rounded-card` (16px).
- **Fonts:** Bricolage Grotesque for headings and Hanken Grotesk for text, loaded with `next/font`.

The same file defines a few shared classes, so pages stay consistent:

| Class | Use it for |
| :--- | :--- |
| `wrap` | The page container. Every page uses it, so edges line up |
| `btn btn-primary` | The main action on a page. Use one per view |
| `btn btn-secondary` | Every other button. Add `btn-sm` for a smaller one |
| `label`, `field`, `field-error`, `hint` | Form fields: label above, error or hint below |
| `card` | A bordered white box |
| `badge`, `badge-ok`, `badge-warn`, `badge-danger` | Small status labels |
| `tbl` | Tables in the host console |
| `skeleton` | Grey placeholder shown while data loads |

---

## Talking to the backend

Pages never fetch data directly. They call a function in `src/services/`, which calls the API through `apiFetch` in `apiClient.ts`. `apiFetch` adds the login token, turns an error response into an `ApiError` carrying the server's own message, and logs the visitor out when the token has expired.

| File | Functions | Backend route |
| :--- | :--- | :--- |
| `authService.ts` | `loginUser`, `registerUser` | `POST /api/auth/login`, `POST /api/auth/register` |
| | `getAllUsers`, `createUser`, `updateUser` | `GET`, `POST /api/users`, `PATCH /api/users/{id}` |
| `eventService.ts` | `getAllEvents`, `getEventById`, `getAllVenues` | `GET /api/events`, `GET /api/events/{id}`, `GET /api/venues` |
| | `createEvent`, `updateEvent`, `cancelEvent` | `POST /api/events`, `PUT` and `DELETE /api/events/{id}` |
| `registrationService.ts` | `getMyRegistrations`, `registerForEvent`, `cancelRegistration` | `GET /api/registrations/me`, `POST` and `DELETE /api/events/{id}/register` |
| `aiService.ts` | `askAssistant`, `getAgentRuns` | `POST /api/chat`, `GET /api/agent/runs` |
| `imageService.ts` | `uploadEventImage` | `POST /api/uploads/images` |

Each service turns the API's rows into the types in `src/types/`, so the pages do not depend on the API's field names. Two things are worked out here because the API does not store them: an event's city and state come from the end of its venue's address ("street, City, State"), and a venue's picture is one of six shared ones.

When something changes the data (a registration, a new event, the assistant running a tool that writes), the code calls `announceDataChanged()`. Every `useLoad` on the page then loads again, so seat counts and lists stay right without a refresh.

---

## The assistant

The conversation lives in `context/ChatContext.tsx`, above the pages, so the box on the home page and the panel in the corner are one conversation and it stays while the visitor moves around. Logging in or out starts a new one.

- `components/home/AssistantSection.tsx` is the box near the top of the home page, with prompts to try.
- `components/site/ChatWidget.tsx` is the panel. It is on the public site and in the host console.
- `components/site/ToolSteps.tsx` draws the tools the agent ran for a reply: the tool name, what it was called with, and, when opened, what came back. Events found by a tool are linked under the steps.

Who is asking decides what the agent may do. A visitor who is not logged in can ask questions and search. A logged-in user can also register and cancel for themselves. A host can also create, change and cancel events and manage venues. The checks are in the backend tools, not in the browser.

---

## Pictures

Every picture is WebP. Show one with the `Photo` component from `components/ui/Photo.tsx`. It fills its parent and crops to it, so the parent decides the shape:

```tsx
<div className="relative aspect-[16/10] overflow-hidden rounded-card">
  <Photo src={event.imageUrl} alt="" sizes="(min-width: 1024px) 380px, 100vw" />
</div>
```

An event without a picture shows its date on a dark block instead (`EventPhoto` in `EventCard.tsx`).

The pictures in `public/images/` were generated with an AI image model as stand-ins. The events seeded by the backend point at them. Replace them with real photos when hosts have them.

**Uploading.** On `/admin/events` a host can add a picture to an event. `prepareImage` in `services/imageService.ts` resizes it to at most 1600 px and converts it to WebP in the browser. `uploadEventImage` then sends it to `POST /api/uploads/images`, and the API stores it in Cloudflare R2 and returns its address. That address is saved on the event as `image_url`.

---

## The map of India

The home page map is drawn from `src/data/indiaStates.json`: one SVG path per state and union territory, already projected to a 1000 unit wide drawing. It loads on its own, after the page.

- **Dots** come from the data. A city gets a dot when an upcoming event or a venue names it and `src/data/cityCoords.ts` has its latitude and longitude. To put a new city on the map, add one line to that file.
- **Clicking** a dot zooms to the city and lists its events and venues beside the map. Clicking a state zooms to the state. The states and the dots share one CSS transition (`.map-move` in `globals.css`), which keeps the dots on their cities while the map moves.
- **Without the map**, the same cities are in the list beside it, so keyboard and screen reader users get everything.

The state boundaries come from [india-state-boundries-geojson](https://github.com/Tanmay53/india-state-boundries-geojson) (Apache License 2.0). They were simplified from about one million points to 14,000, with shared borders simplified once so neighbouring states still meet exactly.

---

## Deploying to Vercel

1. In Vercel choose **Add New > Project** and import the repository.
2. Set **Root Directory** to `frontend`. Vercel detects Next.js and needs no other build setting.
3. Add the environment variable `NEXT_PUBLIC_API_URL` with the address of the API followed by `/api`, for this project `https://event-ai-infosys.onrender.com/api`. The live site is [event-ai-infosys.vercel.app](https://event-ai-infosys.vercel.app).
4. Deploy. Then add the Vercel address to `CORS_ORIGINS` on the API, or the browser will block its requests.

Values that start with `NEXT_PUBLIC_` are built into the site, so redeploy after changing one.

---

## Adding a page

1. Create a folder with a `page.tsx` under `src/app/(site)/` for a public page, or `src/app/admin/(console)/` for a host page.
2. Start the file with `"use client";` if it uses state, effects or browser APIs.
3. Load data with `useLoad` from `src/lib/useLoad.ts`, so loading and error states work the same way as on other pages.
4. Add the link to `LINKS` in `components/site/SiteHeader.tsx`, or to `NAV` in `components/admin/AdminShell.tsx`.

A component that reads the URL (`usePathname`, `useParams`, `useSearchParams`) must sit inside a `<Suspense>` boundary. The layouts and `venues/page.tsx` show how.
