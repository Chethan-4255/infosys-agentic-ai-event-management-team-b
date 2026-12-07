import { RegistrationItem } from "../types";
import { shortDate } from "../lib/format";
import { apiFetch } from "./apiClient";

interface ApiRegistration {
  id: number;
  event_id: number;
  event_title: string;
  event_start_time: string;
  event_end_time: string;
  event_status: string;
  venue_name: string;
  status: string;
  registered_at: string;
}

function toRegistration(row: ApiRegistration): RegistrationItem {
  return {
    id: String(row.id),
    eventId: String(row.event_id),
    eventTitle: row.event_title,
    eventDate: shortDate(row.event_start_time),
    eventStartTime: row.event_start_time,
    venue: row.venue_name,
    status: row.status === "cancelled" ? "CANCELLED" : "CONFIRMED",
    eventClosed: row.event_status !== "scheduled" || new Date(row.event_end_time).getTime() < Date.now(),
    registeredAt: row.registered_at,
  };
}

/** The logged-in user's registrations, newest first. */
export async function getMyRegistrations(): Promise<RegistrationItem[]> {
  const rows = await apiFetch<ApiRegistration[]>("/registrations/me");
  return rows.map(toRegistration).sort((a, b) => b.registeredAt.localeCompare(a.registeredAt));
}

export async function getRegistrationForEvent(eventId: string): Promise<RegistrationItem | null> {
  const rows = await getMyRegistrations();
  return rows.find((row) => row.eventId === eventId && row.status === "CONFIRMED") ?? null;
}

/** Register the logged-in user for an event. One registration per person per event. */
export async function registerForEvent(eventId: string): Promise<RegistrationItem> {
  return toRegistration(await apiFetch<ApiRegistration>(`/events/${eventId}/register`, { method: "POST" }));
}

export async function cancelRegistration(eventId: string): Promise<void> {
  await apiFetch(`/events/${eventId}/register`, { method: "DELETE" });
}
