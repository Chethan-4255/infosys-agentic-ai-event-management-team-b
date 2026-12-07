"use client";

import Link from "next/link";
import { getAllEvents, getAllVenues } from "../../../services/eventService";
import { useLoad } from "../../../lib/useLoad";

export default function AdminOverviewPage() {
  const events = useLoad("admin-overview-events", getAllEvents);
  const venues = useLoad("admin-overview-venues", getAllVenues);

  const all = events.data ?? [];
  const upcoming = all.filter((event) => event.status === "UPCOMING");
  const seatsBooked = upcoming.reduce((sum, event) => sum + (event.totalSeats - event.seatsLeft), 0);
  const seatsTotal = upcoming.reduce((sum, event) => sum + event.totalSeats, 0);

  const figures = [
    ["Upcoming events", upcoming.length.toLocaleString("en-IN")],
    ["People registered", `${seatsBooked.toLocaleString("en-IN")} of ${seatsTotal.toLocaleString("en-IN")}`],
    ["Past events", all.filter((event) => event.status === "COMPLETED").length.toLocaleString("en-IN")],
    ["Venues", (venues.data?.length ?? 0).toLocaleString("en-IN")],
  ];

  return (
    <>
      <div className="flex flex-wrap items-end justify-between gap-4">
        <h1 className="text-3xl">Overview</h1>
        <Link href="/admin/events" className="btn btn-primary btn-sm">Create event</Link>
      </div>

      <dl className="card mt-6 grid divide-line sm:grid-cols-2 sm:divide-x lg:grid-cols-4">
        {figures.map(([label, value]) => (
          <div key={label} className="border-b border-line p-5 last:border-b-0 lg:border-b-0">
            <dt className="text-sm text-ink-3">{label}</dt>
            <dd className="num mt-1 font-display text-2xl font-semibold">
              {events.loading || venues.loading ? <span className="skeleton inline-block h-7 w-20" /> : value}
            </dd>
          </div>
        ))}
      </dl>

      <h2 className="mt-10 text-xl font-medium">Upcoming events</h2>
      <div className="card mt-4 overflow-x-auto">
        <table className="tbl">
          <thead>
            <tr>
              <th>Event</th>
              <th>Date</th>
              <th>Venue</th>
              <th>Registered</th>
            </tr>
          </thead>
          <tbody>
            {upcoming.map((event) => {
              const booked = event.totalSeats - event.seatsLeft;
              return (
                <tr key={event.id}>
                  <td>
                    <Link href={`/events/${event.id}`} className="font-medium hover:text-accent">{event.title}</Link>
                  </td>
                  <td className="num whitespace-nowrap">{event.date}</td>
                  <td>{event.city ? `${event.venue}, ${event.city}` : event.venue}</td>
                  <td className="num whitespace-nowrap">
                    {booked.toLocaleString("en-IN")} / {event.totalSeats.toLocaleString("en-IN")}
                  </td>
                </tr>
              );
            })}
            {!events.loading && upcoming.length === 0 && (
              <tr>
                <td colSpan={4} className="py-10 text-center text-ink-2">No upcoming events. Create one to get started.</td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </>
  );
}
