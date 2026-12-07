export type UserRole = "USER" | "ADMIN";

export interface User {
  id: string;
  name: string;
  email: string;
  role: UserRole;
  isActive?: boolean;
  createdAt?: string;
}

export type EventStatus = "UPCOMING" | "COMPLETED" | "CANCELLED";

export interface EventItem {
  id: string;
  title: string;
  description: string;
  /** Lower-case name from the API, such as "hackathon" or "ai-ml". */
  category: string;
  organizer: string;
  /** Start and end as ISO timestamps. */
  startTime: string;
  endTime: string;
  /** The start day as "12 Dec 2026", in the visitor's time zone. */
  date: string;
  venueId: string;
  /** Venue name. */
  venue: string;
  /** Full address of the venue, ending with the city and state. */
  address: string;
  city?: string;
  state?: string;
  seatsLeft: number;
  totalSeats: number;
  status: EventStatus;
  imageUrl?: string;
}

export interface VenueItem {
  id: string;
  name: string;
  city: string;
  state: string;
  address: string;
  capacity: number;
  facilities: string[];
  imageUrl: string;
  mapUrl: string;
  upcomingEventsCount: number;
}

/** What the admin form sends to create or change an event. */
export interface EventInput {
  title: string;
  description: string;
  category: string;
  venueId: string;
  startTime: string;
  endTime: string;
  capacity: number;
  imageUrl?: string;
}

export interface RegistrationItem {
  id: string;
  eventId: string;
  eventTitle: string;
  /** "12 Dec 2026" */
  eventDate: string;
  eventStartTime: string;
  venue: string;
  status: "CONFIRMED" | "CANCELLED";
  /** True once the event itself has ended or was cancelled by the host. */
  eventClosed: boolean;
  registeredAt: string;
}

/** One tool the assistant ran while answering, as returned by POST /api/chat. */
export interface ToolStep {
  id: string;
  name: string;
  arguments: Record<string, unknown>;
  success: boolean;
  error: string | null;
  result: unknown;
  durationMs: number | null;
}

export interface ChatMessage {
  id: string;
  sender: "user" | "assistant";
  content: string;
  /** Tools the assistant ran for this reply, in order. */
  steps?: ToolStep[];
  /** Knowledge base files the answer was taken from. */
  sources?: string[];
  /** Suggested next questions. */
  followUps?: string[];
  /** Events the reply is about, shown as cards under it. */
  events?: EventItem[];
  failed?: boolean;
}

/** One saved conversation with the assistant, in the list of past chats. */
export interface ChatSummary {
  sessionId: string;
  title: string;
  messageCount: number;
  lastActiveAt: string;
}

/** One recorded turn of the assistant, shown to hosts under Agent activity. */
export interface AgentRun {
  id: string;
  userName: string;
  userEmail: string;
  request: string;
  intent: string;
  response: string;
  succeeded: boolean;
  error: string | null;
  latencyMs: number | null;
  createdAt: string;
  tools: { name: string; input: Record<string, unknown>; success: boolean; error: string | null; latencyMs: number | null }[];
}
