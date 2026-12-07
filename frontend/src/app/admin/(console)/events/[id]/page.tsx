"use client";

import { useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { ArrowLeft, ExternalLink } from "lucide-react";
import EventForm from "../../../../../components/admin/EventForm";
import PolicyManager from "../../../../../components/admin/PolicyManager";
import { announceDataChanged } from "../../../../../services/apiClient";
import { cancelEvent, getAllVenues, getEventById, getEventParticipants } from "../../../../../services/eventService";
import { priceLabel, shortDate, timeRange } from "../../../../../lib/format";
import { useLoad } from "../../../../../lib/useLoad";
import { EventItem } from "../../../../../types";

const STATUS_LABEL: Record<EventItem["status"], string> = { UPCOMING: "Upcoming", COMPLETED: "Ended", CANCELLED: "Cancelled" };

/** One event in the host console: every detail can be changed here, with who registered and cancelling. */
export default function AdminEventPage() {
  const { id } = useParams<{ id: string }>();
  const event = useLoad(`admin-event-${id}`, () => getEventById(id));
  const venues = useLoad("admin-event-venues", getAllVenues);
  const participants = useLoad(`admin-event-participants-${id}`, () => getEventParticipants(id));
  const [confirmCancel, setConfirmCancel] = useState(false);
  const [cancelling, setCancelling] = useState(false);
  const [cancelError, setCancelError] = useState("");

  const handleCancel = async () => {
    setCancelling(true);
    setCancelError("");
    try {
      await cancelEvent(id);
      setConfirmCancel(false);
      announceDataChanged();
    } catch (error) {
      setCancelError(error instanceof Error ? error.message : "The event could not be cancelled. Please try again.");
    } finally {
      setCancelling(false);
    }
  };

  const back = (
    <Link href="/admin/events" className="inline-flex items-center gap-1.5 text-[15px] text-ink-2 hover:text-ink">
      <ArrowLeft className="h-4 w-4" aria-hidden /> All events
    </Link>
  );

  if (event.loading && !event.data) {
    return (
      <>
        {back}
        <div className="skeleton mt-6 h-10 w-2/3" aria-hidden />
        <div className="skeleton mt-6 h-96 w-full" aria-hidden />
      </>
    );
  }
  if (event.error || !event.data) {
    return (
      <>
        {back}
        <div className="card mt-6 p-6" role="alert">
          <p className="font-medium">{event.error ? "The event could not be loaded" : "There is no such event"}</p>
          {event.error && <p className="mt-1 text-ink-2">{event.error}</p>}
          {event.error && <button type="button" onClick={event.reload} className="btn btn-secondary btn-sm mt-4">Try again</button>}
        </div>
      </>
    );
  }

  const current = event.data;
  const confirmed = (participants.data ?? []).filter((p) => p.status === "CONFIRMED");
  const editable = current.status === "UPCOMING";

  return (
    <>
      {back}
      <div className="mt-4 flex flex-wrap items-start justify-between gap-4">
        <div className="min-w-0">
          <h1 className="text-3xl">{current.title}</h1>
          <p className="num mt-1 text-ink-2">
            {current.date}, {timeRange(current.startTime, current.endTime)} · {current.venue}
            {current.city ? `, ${current.city}` : ""}
          </p>
        </div>
        <div className="flex items-center gap-3">
          <span className={`badge ${current.status === "UPCOMING" ? "badge-ok" : ""}`}>{STATUS_LABEL[current.status]}</span>
          <Link href={`/events/${current.id}`} target="_blank" className="inline-flex items-center gap-1 text-[15px] text-ink-2 hover:text-ink">
            Public page <ExternalLink className="h-3.5 w-3.5" aria-hidden />
          </Link>
        </div>
      </div>

      <div className="mt-6 grid gap-6 lg:grid-cols-[1fr_320px]">
        <div>
          {editable ? (
            <EventForm
              key={current.id}
              event={current}
              venues={venues.data ?? []}
              onSaved={() => announceDataChanged()}
            />
          ) : (
            <div className="card p-6">
              <p className="font-medium">This event can no longer be changed</p>
              <p className="mt-1 text-ink-2">
                {current.status === "CANCELLED" ? "It was cancelled." : "It has already ended."} Create a new event instead.
              </p>
            </div>
          )}

          <section className="card mt-6 p-6" aria-labelledby="event-policies">
            <h2 id="event-policies" className="text-xl font-medium">Policies for this event</h2>
            <p className="mt-1 text-[15px] text-ink-2">
              Rules that only this event has, such as team size, what to bring or check-in times. The policies of{" "}
              <Link href="/admin/venues" className="link">{current.venue}</Link> and the{" "}
              <Link href="/admin/policies" className="link">site-wide ones</Link> apply too. Attendees see these on the event
              page, and the assistant answers from them.
            </p>
            <div className="mt-5">
              <PolicyManager scope={{ eventId: current.id }} emptyText="This event has no rules of its own yet." />
            </div>
          </section>
        </div>

        <aside className="space-y-6">
          <div className="card p-5">
            <h2 className="text-lg font-medium">Registrations</h2>
            <p className="num mt-1 text-ink-2">
              {confirmed.length.toLocaleString("en-IN")} of {current.totalSeats.toLocaleString("en-IN")} seats taken
            </p>
            {participants.error && <p className="mt-3 text-sm text-danger">{participants.error}</p>}
            {participants.loading && !participants.data && <div className="skeleton mt-3 h-16 w-full" aria-hidden />}
            {participants.data && participants.data.length === 0 && (
              <p className="mt-3 text-[15px] text-ink-3">Nobody has registered yet.</p>
            )}
            {participants.data && participants.data.length > 0 && (
              <ul className="mt-3 max-h-80 divide-y divide-line overflow-y-auto">
                {participants.data.map((person) => (
                  <li key={person.id} className="py-2.5">
                    <p className="flex items-baseline justify-between gap-2">
                      <span className="truncate font-medium">{person.name}</span>
                      {person.status === "CANCELLED" && <span className="shrink-0 text-sm text-ink-3">Cancelled</span>}
                    </p>
                    <p className="truncate text-sm text-ink-3">{person.email}</p>
                    <p className="num text-sm text-ink-3">
                      Registered {shortDate(person.registeredAt)}
                      {person.ticketPrice !== undefined && ` · ${person.ticketType}, ${priceLabel(person.ticketPrice)}`}
                    </p>
                  </li>
                ))}
              </ul>
            )}
          </div>

          {editable && (
            <div className="card border-danger/30 p-5">
              <h2 className="text-lg font-medium">Cancel the event</h2>
              <p className="mt-1 text-[15px] text-ink-2">Everyone registered is cancelled too, and the event cannot be reopened.</p>
              {confirmCancel ? (
                <div className="mt-4 flex flex-wrap gap-2">
                  <button type="button" onClick={handleCancel} disabled={cancelling} className="btn btn-sm bg-danger text-white hover:bg-danger/90">
                    {cancelling ? "Cancelling…" : "Yes, cancel event"}
                  </button>
                  <button type="button" onClick={() => setConfirmCancel(false)} disabled={cancelling} className="btn btn-secondary btn-sm">
                    Keep it
                  </button>
                </div>
              ) : (
                <button type="button" onClick={() => setConfirmCancel(true)} className="btn btn-secondary btn-sm mt-4">
                  Cancel event
                </button>
              )}
              {cancelError && <p className="mt-2 text-sm text-danger" role="alert">{cancelError}</p>}
            </div>
          )}
        </aside>
      </div>
    </>
  );
}
