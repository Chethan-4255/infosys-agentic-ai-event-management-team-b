"use client";

import { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { ChevronRight, Search } from "lucide-react";
import EventForm from "../../../../components/admin/EventForm";
import Photo from "../../../../components/ui/Photo";
import { announceDataChanged } from "../../../../services/apiClient";
import { getAllEvents, getAllVenues } from "../../../../services/eventService";
import { categoryLabel } from "../../../../lib/format";
import { useLoad } from "../../../../lib/useLoad";
import { EventItem } from "../../../../types";

const STATUS_LABEL: Record<EventItem["status"], string> = { UPCOMING: "Upcoming", COMPLETED: "Ended", CANCELLED: "Cancelled" };

export default function AdminEventsPage() {
  const router = useRouter();
  const loaded = useLoad("admin-events", getAllEvents);
  const venues = useLoad("admin-events-venues", getAllVenues);
  const [creating, setCreating] = useState(false);
  const [search, setSearch] = useState("");
  const [status, setStatus] = useState<"ALL" | EventItem["status"]>("UPCOMING");
  const [category, setCategory] = useState("ALL");

  const events = loaded.data ?? [];
  const query = search.trim().toLowerCase();
  const categories = [...new Set(events.map((event) => event.category))].sort();
  const shown = events.filter(
    (event) =>
      (status === "ALL" || event.status === status) &&
      (category === "ALL" || event.category === category) &&
      (query === "" ||
        [event.title, event.venue, event.city ?? "", event.organizer].some((text) => text.toLowerCase().includes(query)))
  );

  return (
    <>
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-3xl">Events</h1>
          <p className="mt-1 max-w-[62ch] text-ink-2">
            Open an event to change any of its details, see who registered or cancel it. You can also tell the assistant in
            the corner, for example “create a workshop at T-Hub next Saturday for 120 people”.
          </p>
        </div>
        {!creating && (
          <button type="button" onClick={() => setCreating(true)} className="btn btn-primary btn-sm">Create event</button>
        )}
      </div>

      {creating && (
        <div className="mt-6">
          <EventForm
            venues={venues.data ?? []}
            onSaved={(event) => {
              announceDataChanged();
              router.push(`/admin/events/${event.id}`);
            }}
            onDiscard={() => setCreating(false)}
          />
        </div>
      )}

      <div className="mt-6 grid gap-4 sm:grid-cols-[1.6fr_1fr_1fr]">
        <div>
          <label htmlFor="event-search" className="label">Search</label>
          <div className="relative">
            <Search className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-3" aria-hidden />
            <input
              id="event-search"
              type="search"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Title, venue, city or organiser"
              className="field pl-10"
            />
          </div>
        </div>
        <div>
          <label htmlFor="event-status" className="label">Status</label>
          <select id="event-status" value={status} onChange={(e) => setStatus(e.target.value as typeof status)} className="field">
            <option value="UPCOMING">Upcoming</option>
            <option value="COMPLETED">Ended</option>
            <option value="CANCELLED">Cancelled</option>
            <option value="ALL">Any status</option>
          </select>
        </div>
        <div>
          <label htmlFor="event-type" className="label">Type</label>
          <select id="event-type" value={category} onChange={(e) => setCategory(e.target.value)} className="field">
            <option value="ALL">All types</option>
            {categories.map((c) => <option key={c} value={c}>{categoryLabel(c)}</option>)}
          </select>
        </div>
      </div>

      {loaded.error && (
        <div className="card mt-6 p-6" role="alert">
          <p className="font-medium">Events could not be loaded</p>
          <p className="mt-1 text-ink-2">{loaded.error}</p>
          <button type="button" onClick={loaded.reload} className="btn btn-secondary btn-sm mt-4">Try again</button>
        </div>
      )}

      <p className="num mt-6 text-sm text-ink-3">
        {loaded.loading ? "Loading events" : `${shown.length} of ${events.length} events`}
      </p>
      <div className="card mt-2 overflow-x-auto">
        <table className="tbl">
          <thead>
            <tr>
              <th>Event</th>
              <th>Type</th>
              <th>Date</th>
              <th>Registered</th>
              <th>Status</th>
              <th><span className="sr-only">Open</span></th>
            </tr>
          </thead>
          <tbody>
            {loaded.loading && (
              <tr><td colSpan={6}><div className="skeleton h-6 w-full" aria-hidden /></td></tr>
            )}
            {shown.map((event) => (
              <tr
                key={event.id}
                onClick={() => router.push(`/admin/events/${event.id}`)}
                className="cursor-pointer transition-colors duration-150 hover:bg-paper"
              >
                <td>
                  <div className="flex items-center gap-3">
                    <span className="relative h-10 w-14 shrink-0 overflow-hidden rounded-[6px] bg-paper">
                      {event.imageUrl && <Photo src={event.imageUrl} alt="" sizes="56px" />}
                    </span>
                    <span className="min-w-0">
                      <Link
                        href={`/admin/events/${event.id}`}
                        onClick={(e) => e.stopPropagation()}
                        className="font-medium hover:text-accent"
                      >
                        {event.title}
                      </Link>
                      <span className="block text-sm text-ink-3">{event.city ? `${event.venue}, ${event.city}` : event.venue}</span>
                    </span>
                  </div>
                </td>
                <td className="whitespace-nowrap">{categoryLabel(event.category)}</td>
                <td className="num whitespace-nowrap">{event.date}</td>
                <td className="num whitespace-nowrap">
                  {(event.totalSeats - event.seatsLeft).toLocaleString("en-IN")} / {event.totalSeats.toLocaleString("en-IN")}
                </td>
                <td>
                  <span className={`badge ${event.status === "UPCOMING" ? "badge-ok" : ""}`}>{STATUS_LABEL[event.status]}</span>
                </td>
                <td className="text-right text-ink-3">
                  <ChevronRight className="ml-auto h-4 w-4" aria-hidden />
                </td>
              </tr>
            ))}
            {!loaded.loading && !loaded.error && shown.length === 0 && (
              <tr>
                <td colSpan={6} className="py-10 text-center text-ink-2">
                  {events.length === 0 ? "No events yet. Create the first one." : "No events match. Change the search or filters."}
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </>
  );
}
