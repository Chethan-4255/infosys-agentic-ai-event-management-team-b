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

/** One kind of ticket an event offers, such as "VIP" for ₹999. */
export interface TicketTypeItem {
  id: string;
  name: string;
  /** Whole rupees; 0 is free. */
  price: number;
  /** Seats kept for this type. Missing when it shares the event's seats. */
  seats?: number;
  description: string;
  /** People holding this ticket now. */
  registered: number;
  /** Tickets of this type that can still be taken. */
  seatsLeft: number;
}

/** A ticket type in the host's event form. `id` is set for one that already exists. */
export interface TicketTypeInput {
  id?: string;
  name: string;
  price: number;
  seats?: number;
  description: string;
}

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
  /** Cheapest first. Empty for a free event. */
  ticketTypes: TicketTypeItem[];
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
  isActive: boolean;
  /** Where the venue is on the map. Missing when its address could not be found. */
  latitude?: number;
  longitude?: number;
}

/** What the host form sends to add or change a venue. */
export interface VenueInput {
  name: string;
  /** Full address, ending with the city and state. */
  location: string;
  capacity: number;
  amenities: string[];
  isActive: boolean;
}

/** One person registered for an event, as hosts see it. */
export interface Participant {
  id: string;
  name: string;
  email: string;
  status: "CONFIRMED" | "CANCELLED";
  registeredAt: string;
  ticketType: string;
  /** Rupees, when the event had ticket types. */
  ticketPrice?: number;
}

/** A policy document the assistant answers questions from. */
export interface PolicyDocument {
  id: string;
  title: string;
  /** File name it is stored under, which the assistant names as its source. */
  source: string;
  category: string;
  /** The event or venue it belongs to. Both missing means it applies to the whole site. */
  eventId?: string;
  venueId?: string;
  /** "Whole site", "Venue: T-Hub Innovation Hall" or "Event: Namma Hack". */
  appliesTo: string;
  chunks: number;
  words: number;
  preview: string;
  updatedAt: string;
  /** The whole text, when one document was loaded. */
  text?: string;
}

/** A rule shown on an event's public page: the event's own, or its venue's. */
export interface EventRule {
  id: string;
  title: string;
  appliesTo: string;
  text: string;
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
  organizer?: string;
  imageUrl?: string;
  ticketTypes: TicketTypeInput[];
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
  /** Name of the ticket type, such as "VIP". "standard" on an event without ticket types. */
  ticketType: string;
  /** Price in rupees when they registered. Missing on an event without ticket types. */
  ticketPrice?: number;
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
