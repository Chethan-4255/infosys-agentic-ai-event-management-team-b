"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { DateBlock } from "../../../components/events/EventCard";
import { useAuth } from "../../../context/AuthContext";
import { announceDataChanged } from "../../../services/apiClient";
import { cancelRegistration, getMyRegistrations } from "../../../services/registrationService";
import { priceLabel, shortDate } from "../../../lib/format";
import { useLoad } from "../../../lib/useLoad";

type Filter = "ALL" | "CONFIRMED" | "CANCELLED";

export default function RegistrationsPage() {
  const router = useRouter();
  const { user, ready } = useAuth();
  const { data, loading, error, reload } = useLoad(`registrations-${user?.id ?? "guest"}`, () =>
    user ? getMyRegistrations() : Promise.resolve([])
  );
  const [filter, setFilter] = useState<Filter>("ALL");
  const [confirmingId, setConfirmingId] = useState<string | null>(null);
  const [cancelError, setCancelError] = useState("");

  // This is the one public-site page that needs an account.
  useEffect(() => {
    if (ready && !user) router.replace("/login?next=%2Fregistrations");
  }, [ready, user, router]);

  if (!ready || !user) {
    return (
      <div className="wrap pt-12" aria-hidden>
        <div className="skeleton h-12 w-64" />
        <div className="skeleton mt-8 h-24 w-full" />
      </div>
    );
  }

  const registrations = (data ?? []).filter((row) => filter === "ALL" || row.status === filter);

  const handleCancel = async (eventId: string) => {
    setCancelError("");
    try {
      await cancelRegistration(eventId);
      setConfirmingId(null);
      announceDataChanged();
    } catch (e) {
      setCancelError(e instanceof Error ? e.message : "The registration could not be cancelled. Please try again.");
    }
  };

  return (
    <div className="wrap pt-12">
      <h1 className="text-4xl sm:text-5xl">My registrations</h1>
      <p className="mt-3 text-ink-2">Events you registered for with {user.email}.</p>

      <div className="mt-8 flex gap-2" role="group" aria-label="Filter registrations">
        {(
          [
            ["ALL", "All"],
            ["CONFIRMED", "Confirmed"],
            ["CANCELLED", "Cancelled"],
          ] as [Filter, string][]
        ).map(([value, label]) => (
          <button
            key={value}
            type="button"
            aria-pressed={filter === value}
            onClick={() => setFilter(value)}
            className="btn btn-secondary btn-sm aria-pressed:border-ink aria-pressed:bg-ink aria-pressed:text-white"
          >
            {label}
          </button>
        ))}
      </div>

      {loading && <div className="skeleton mt-6 h-24 w-full" aria-hidden />}

      {error && (
        <div className="card mt-6 p-8">
          <h2 className="text-xl font-medium">Your registrations could not be loaded</h2>
          <p className="mt-2 text-ink-2">{error}</p>
          <button type="button" onClick={reload} className="btn btn-secondary mt-5">Try again</button>
        </div>
      )}

      {!loading && !error && registrations.length === 0 && (
        <div className="card mt-6 p-10 text-center">
          <h2 className="text-xl font-medium">
            {filter === "ALL" ? "You have not registered for anything yet" : `No ${filter.toLowerCase()} registrations`}
          </h2>
          <p className="mt-2 text-ink-2">Events you register for show up here, whether you used the button or the assistant.</p>
          <Link href="/events" className="btn btn-primary mt-6">Browse events</Link>
        </div>
      )}

      <ul className="mt-6 border-t border-ink">
        {registrations.map((row) => {
          const isCancelled = row.status === "CANCELLED";
          const canCancel = !isCancelled && !row.eventClosed;
          return (
            <li key={row.id} className="border-b border-line py-5">
              <div className="flex flex-col gap-4 sm:flex-row sm:items-center">
                <div className="flex min-w-0 flex-1 items-center gap-4">
                  <DateBlock date={row.eventDate} muted={isCancelled || row.eventClosed} />
                  <div className="min-w-0">
                    <Link href={`/events/${row.eventId}`} className="line-clamp-1 text-lg font-medium hover:text-accent">
                      {row.eventTitle}
                    </Link>
                    <p className="line-clamp-1 text-[15px] text-ink-2">{row.venue}</p>
                    <p className="num mt-1 text-sm text-ink-3">
                      Registration no. {row.id} · registered {shortDate(row.registeredAt)}
                      {row.ticketPrice !== undefined && ` · ${row.ticketType}, ${priceLabel(row.ticketPrice)}`}
                    </p>
                  </div>
                </div>

                <div className="flex items-center gap-4 sm:justify-end">
                  <span className={`badge ${isCancelled ? "" : "badge-ok"}`}>{isCancelled ? "Cancelled" : "Confirmed"}</span>
                  {canCancel && confirmingId !== row.id && (
                    <button type="button" onClick={() => setConfirmingId(row.id)} className="btn btn-secondary btn-sm">
                      Cancel
                    </button>
                  )}
                </div>
              </div>

              {confirmingId === row.id && (
                <div className="mt-4 rounded-panel bg-surface p-4">
                  <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
                    <p className="text-[15px]">Cancel your registration for this event? Your seat goes back to other attendees.</p>
                    <div className="flex gap-2">
                      <button type="button" onClick={() => handleCancel(row.eventId)} className="btn btn-secondary btn-sm">
                        Yes, cancel it
                      </button>
                      <button type="button" onClick={() => setConfirmingId(null)} className="btn btn-secondary btn-sm">
                        Keep my seat
                      </button>
                    </div>
                  </div>
                  <p className="field-error" role="alert">{cancelError}</p>
                </div>
              )}
            </li>
          );
        })}
      </ul>
    </div>
  );
}
