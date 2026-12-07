import { EventInput, EventItem, VenueItem } from "../types";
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
}

interface ApiVenue {
  id: number;
  name: string;
  location: string;
  capacity: number;
  amenities: string[];
  is_active: boolean;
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

export async function getAllVenues(): Promise<VenueItem[]> {
  const [venues, events] = await Promise.all([apiFetch<ApiVenue[]>("/venues"), getAllEvents()]);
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
    ...(input.imageUrl ? { image_url: input.imageUrl } : {}),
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
