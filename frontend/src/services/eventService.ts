import { EventInput, EventItem, Participant, TicketTypeItem, VenueInput, VenueItem } from "../types";
import { shortDate } from "../lib/format";
import { ApiError, apiFetch } from "./apiClient";

export interface ApiEvent {
  id: number;
  title: string;
  description: string;
  venue_id: number;
  venue_name: string;
  venue_location: string;
  start_time: string;
  end_time: string;
  capacity: number;
  status: string;
  category: string;
  organizer: string;
  image_url: string | null;
  available_seats: number;
  /** Missing in chats saved before events had ticket types. */
  ticket_types?: ApiTicketType[];
}

interface ApiTicketType {
  id: number;
  name: string;
  price: number;
  seats: number | null;
  description: string;
  registered: number;
  seats_left: number;
}

function toTicketType(ticket: ApiTicketType): TicketTypeItem {
  return {
    id: String(ticket.id),
    name: ticket.name,
    price: ticket.price,
    seats: ticket.seats ?? undefined,
    description: ticket.description,
    registered: ticket.registered,
    seatsLeft: ticket.seats_left,
  };
}

interface ApiVenue {
  id: number;
  name: string;
  location: string;
  capacity: number;
  amenities: string[];
  is_active: boolean;
  latitude: number | null;
  longitude: number | null;
}

// Venues have no picture of their own yet, so these are shared out in turn.
const VENUE_PHOTOS = [
  "/images/venues/convention-hall.webp",
  "/images/venues/expo-hall.webp",
  "/images/venues/auditorium.webp",
  "/images/venues/seminar-hall.webp",
  "/images/venues/exterior.webp",
  "/images/venues/innovation-hub.webp",
];

/** A venue's location is written "street, City, State". Returns the last two parts. */
export function cityAndState(location: string): { city: string; state: string } {
  const parts = location.split(",").map((part) => part.trim()).filter(Boolean);
  if (parts.length < 2) return { city: parts[0] ?? "", state: "" };
  return { city: parts[parts.length - 2], state: parts[parts.length - 1] };
}

export function toEvent(event: ApiEvent): EventItem {
  const { city, state } = cityAndState(event.venue_location);
  const ended = event.status === "completed" || new Date(event.end_time).getTime() < Date.now();
  return {
    id: String(event.id),
    title: event.title,
    description: event.description,
    category: event.category,
    organizer: event.organizer,
    startTime: event.start_time,
    endTime: event.end_time,
    date: shortDate(event.start_time),
    venueId: String(event.venue_id),
    venue: event.venue_name,
    address: event.venue_location,
    city: city || undefined,
    state: state || undefined,
    seatsLeft: event.available_seats,
    totalSeats: event.capacity,
    status: event.status === "cancelled" ? "CANCELLED" : ended ? "COMPLETED" : "UPCOMING",
    imageUrl: event.image_url ?? undefined,
    ticketTypes: (event.ticket_types ?? []).map(toTicketType),
  };
}

function toVenue(venue: ApiVenue, upcomingEventsCount: number): VenueItem {
  const { city, state } = cityAndState(venue.location);
  return {
    id: String(venue.id),
    name: venue.name,
    city,
    state,
    address: venue.location,
    capacity: venue.capacity,
    facilities: venue.amenities,
    imageUrl: VENUE_PHOTOS[(venue.id - 1) % VENUE_PHOTOS.length],
    mapUrl: `https://www.google.com/maps/search/?api=1&query=${encodeURIComponent(`${venue.name}, ${venue.location}`)}`,
    upcomingEventsCount,
    isActive: venue.is_active,
    latitude: venue.latitude ?? undefined,
    longitude: venue.longitude ?? undefined,
  };
}

/** Every event, earliest first. Cancelled events are included so hosts can see them. */
export async function getAllEvents(): Promise<EventItem[]> {
  const data = await apiFetch<{ events: ApiEvent[] }>("/events?limit=100");
  return data.events.map(toEvent);
}

export async function getEventById(id: string): Promise<EventItem | undefined> {
  try {
    return toEvent(await apiFetch<ApiEvent>(`/events/${encodeURIComponent(id)}`));
  } catch (error) {
    // No such event (or an id that is not a number): the page shows "not found".
    if (error instanceof ApiError && (error.status === 404 || error.status === 422)) return undefined;
    throw error;
  }
}

/** Open venues, or every venue with `includeClosed` (hosts only; ignored for others). */
export async function getAllVenues(includeClosed = false): Promise<VenueItem[]> {
  const [venues, events] = await Promise.all([
    apiFetch<ApiVenue[]>(includeClosed ? "/venues?include_inactive=true" : "/venues"),
    getAllEvents(),
  ]);
  const upcoming = new Map<string, number>();
  for (const event of events) {
    if (event.status === "UPCOMING") upcoming.set(event.venueId, (upcoming.get(event.venueId) ?? 0) + 1);
  }
  return venues.map((venue) => toVenue(venue, upcoming.get(String(venue.id)) ?? 0));
}

// ---- Changes, for hosts ----

function toBody(input: EventInput) {
  return {
    title: input.title,
    description: input.description,
    category: input.category,
    venue_id: Number(input.venueId),
    start_time: input.startTime,
    end_time: input.endTime,
    capacity: input.capacity,
    ...(input.organizer ? { organizer: input.organizer } : {}),
    ...(input.imageUrl ? { image_url: input.imageUrl } : {}),
    ticket_types: input.ticketTypes.map((ticket) => ({
      ...(ticket.id ? { id: Number(ticket.id) } : {}),
      name: ticket.name,
      price: ticket.price,
      seats: ticket.seats ?? null,
      description: ticket.description,
    })),
  };
}

export async function createEvent(input: EventInput): Promise<EventItem> {
  return toEvent(await apiFetch<ApiEvent>("/events", { method: "POST", body: JSON.stringify(toBody(input)) }));
}

export async function updateEvent(id: string, input: EventInput): Promise<EventItem> {
  return toEvent(await apiFetch<ApiEvent>(`/events/${id}`, { method: "PUT", body: JSON.stringify(toBody(input)) }));
}

/** Cancel an event. Everyone registered for it is cancelled too. */
export async function cancelEvent(id: string): Promise<void> {
  await apiFetch(`/events/${id}`, { method: "DELETE" });
}

interface ApiParticipant {
  id: number;
  participant_name: string;
  participant_email: string;
  status: string;
  registered_at: string;
  ticket_type: string;
  ticket_price: number | null;
}

/** Everyone who registered for an event, newest first. Hosts only. */
export async function getEventParticipants(eventId: string): Promise<Participant[]> {
  const rows = await apiFetch<ApiParticipant[]>(`/events/${encodeURIComponent(eventId)}/registrations`);
  return rows
    .map((row) => ({
      id: String(row.id),
      name: row.participant_name,
      email: row.participant_email,
      status: row.status === "cancelled" ? ("CANCELLED" as const) : ("CONFIRMED" as const),
      registeredAt: row.registered_at,
      ticketType: row.ticket_type,
      ticketPrice: row.ticket_price ?? undefined,
    }))
    .sort((a, b) => b.registeredAt.localeCompare(a.registeredAt));
}

function toVenueBody(input: VenueInput) {
  return {
    name: input.name,
    location: input.location,
    capacity: input.capacity,
    amenities: input.amenities,
    is_active: input.isActive,
  };
}

/** Add a venue. The server looks up where it is on the map from the address. */
export async function createVenue(input: VenueInput): Promise<VenueItem> {
  return toVenue(await apiFetch<ApiVenue>("/venues", { method: "POST", body: JSON.stringify(toVenueBody(input)) }), 0);
}

/** Change a venue. A new name or address gets a new map position. */
export async function updateVenue(id: string, input: VenueInput): Promise<VenueItem> {
  return toVenue(
    await apiFetch<ApiVenue>(`/venues/${encodeURIComponent(id)}`, { method: "PUT", body: JSON.stringify(toVenueBody(input)) }),
    0
  );
}
