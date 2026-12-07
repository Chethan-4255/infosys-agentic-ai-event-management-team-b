"use client";

import { useState } from "react";
import Link from "next/link";
import { CircleCheck } from "lucide-react";
import { EventItem, RegistrationItem } from "../../types";
import { useAuth } from "../../context/AuthContext";
import { announceDataChanged } from "../../services/apiClient";
import { cancelRegistration, getRegistrationForEvent, registerForEvent } from "../../services/registrationService";
import { isOpen, priceLabel, seatsLabel } from "../../lib/format";
import { useLoad } from "../../lib/useLoad";

/**
 * The registration box on an event page. Anyone can see how many seats are left.
 * A visitor who is not logged in is sent to log in or sign up first, and comes
 * straight back to this event afterwards. One seat per account. When the event has
 * ticket types, the visitor picks one; otherwise registration is free.
 */
export default function RegistrationPanel({ event }: { event: EventItem }) {
  const { user, ready } = useAuth();
  const existing = useLoad<RegistrationItem | null>(`registration-${event.id}-${user?.id ?? "guest"}`, () =>
    user ? getRegistrationForEvent(event.id) : Promise.resolve(null)
  );
  const [confirmingCancel, setConfirmingCancel] = useState(false);
  const [justCancelled, setJustCancelled] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [picked, setPicked] = useState<string | null>(null);

  const registration = existing.data;
  const seats = seatsLabel(event);
  const returnTo = encodeURIComponent(`/events/${event.id}`);
  const tickets = event.ticketTypes;
  // The visitor's choice, or else the first ticket that is still available.
  const chosen =
    tickets.find((ticket) => ticket.id === picked && ticket.seatsLeft > 0) ?? tickets.find((ticket) => ticket.seatsLeft > 0);
  const soldOut = tickets.length > 0 && !chosen;

  const handleRegister = async () => {
    setBusy(true);
    setError("");
    try {
      await registerForEvent(event.id, chosen?.id);
      setJustCancelled(false);
      // Loads the registration above and the seat count on the page again.
      announceDataChanged();
    } catch (e) {
      setError(e instanceof Error ? e.message : "You could not be registered. Please try again.");
    } finally {
      setBusy(false);
    }
  };

  const handleCancel = async () => {
    setBusy(true);
    setError("");
    try {
      await cancelRegistration(event.id);
      setJustCancelled(true);
      setConfirmingCancel(false);
      announceDataChanged();
    } catch (e) {
      setError(e instanceof Error ? e.message : "The registration could not be cancelled. Please try again.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <aside className="card p-6 sm:p-7" aria-label="Registration">
      <div className="flex items-baseline justify-between gap-4">
        <p className="font-display text-2xl font-semibold">Registration</p>
        <p className={`num text-[15px] ${seats.tone === "warn" ? "font-semibold text-warn" : "text-ink-2"}`}>{seats.text}</p>
      </div>
      <p className="mt-1 text-[15px] text-ink-3">
        {tickets.length === 0 ? "Free to register, one seat per account" : "Pick a ticket, one per account. The site takes no payments."}
      </p>

      {tickets.length > 0 && !registration && isOpen(event) && (
        <fieldset className="mt-5">
          <legend className="sr-only">Ticket</legend>
          <div className="space-y-2">
            {tickets.map((ticket) => {
              const gone = ticket.seatsLeft === 0;
              const selected = chosen?.id === ticket.id;
              return (
                <label
                  key={ticket.id}
                  className={`flex cursor-pointer gap-3 rounded-panel border p-3 transition-colors ${
                    gone ? "cursor-not-allowed border-line opacity-60" : selected ? "border-ink bg-paper" : "border-line hover:border-ink-3"
                  }`}
                >
                  <input
                    type="radio"
                    name={`ticket-${event.id}`}
                    value={ticket.id}
                    checked={selected}
                    disabled={gone}
                    onChange={() => setPicked(ticket.id)}
                    className="mt-1 accent-[var(--color-ink)]"
                  />
                  <span className="min-w-0 flex-1">
                    <span className="flex items-baseline justify-between gap-3">
                      <span className="font-semibold">{ticket.name}</span>
                      <span className="num font-semibold">{priceLabel(ticket.price)}</span>
                    </span>
                    {ticket.description && <span className="mt-0.5 block text-sm text-ink-2">{ticket.description}</span>}
                    {(gone || ticket.seats !== undefined) && (
                      <span className="num mt-0.5 block text-sm text-ink-3">
                        {gone ? "Sold out" : `${ticket.seatsLeft.toLocaleString("en-IN")} left`}
                      </span>
                    )}
                  </span>
                </label>
              );
            })}
          </div>
        </fieldset>
      )}

      <div className="mt-6 border-t border-line pt-6">
        {!ready || existing.loading ? (
          <div className="skeleton h-11 w-full" aria-hidden />
        ) : registration ? (
          <div>
            <p className="flex items-center gap-2 font-semibold text-ok">
              <CircleCheck className="h-5 w-5" aria-hidden /> You are registered
            </p>
            <dl className="mt-4 space-y-2 text-[15px]">
              <div className="flex justify-between">
                <dt className="text-ink-3">Registration no.</dt>
                <dd className="num font-semibold">{registration.id}</dd>
              </div>
              <div className="flex justify-between gap-4">
                <dt className="text-ink-3">Name</dt>
                <dd className="text-right">{user?.name}</dd>
              </div>
              {registration.ticketPrice !== undefined && (
                <div className="flex justify-between gap-4">
                  <dt className="text-ink-3">Ticket</dt>
                  <dd className="num text-right">
                    {registration.ticketType}, {priceLabel(registration.ticketPrice)}
                  </dd>
                </div>
              )}
            </dl>
            <Link href="/registrations" className="btn btn-primary btn-block mt-6">View my registrations</Link>
            {event.status === "UPCOMING" &&
              (confirmingCancel ? (
                <div className="mt-4 rounded-panel bg-paper p-4">
                  <p className="text-[15px]">Cancel your registration? Your seat goes back to other attendees.</p>
                  <div className="mt-3 flex gap-2">
                    <button type="button" onClick={handleCancel} disabled={busy} className="btn btn-secondary btn-sm flex-1">
                      {busy ? "Cancelling…" : "Yes, cancel it"}
                    </button>
                    <button type="button" onClick={() => setConfirmingCancel(false)} className="btn btn-secondary btn-sm flex-1">
                      Keep my seat
                    </button>
                  </div>
                </div>
              ) : (
                <button type="button" onClick={() => setConfirmingCancel(true)} className="link mt-4 block text-[15px]">
                  Cancel registration
                </button>
              ))}
            <p className="field-error" role="alert">{error}</p>
          </div>
        ) : !isOpen(event) || soldOut ? (
          <p className="text-ink-2">
            {event.status === "CANCELLED"
              ? "This event was cancelled by the host."
              : event.status === "COMPLETED"
                ? "This event has ended."
                : soldOut && event.seatsLeft > 0
                  ? "Every ticket for this event is sold out."
                  : "Every seat for this event is taken."}{" "}
            <Link href="/events" className="link">See other events</Link>
          </p>
        ) : user ? (
          <div>
            <p className="text-[15px] text-ink-2">
              Registering as <span className="font-semibold text-ink">{user.name}</span> ({user.email})
            </p>
            <button type="button" onClick={handleRegister} disabled={busy} className="btn btn-primary btn-block mt-4">
              {busy
                ? "Registering…"
                : chosen
                  ? `Register with ${chosen.name}${chosen.price > 0 ? ` (${priceLabel(chosen.price)})` : ""}`
                  : "Register for this event"}
            </button>
            <p className="field-error" role="alert">{error}</p>
            {justCancelled && <p className="text-sm text-ink-3">Your earlier registration was cancelled.</p>}
          </div>
        ) : (
          <div>
            <p className="text-[15px] text-ink-2">Log in to register, so the seat is held in your name.</p>
            <Link href={`/login?next=${returnTo}`} className="btn btn-primary btn-block mt-4">Log in to register</Link>
            <Link href={`/register?next=${returnTo}`} className="btn btn-secondary btn-block mt-2">Create an account</Link>
            <p className="mt-4 text-sm text-ink-3">Or ask the assistant to register you once you are logged in.</p>
          </div>
        )}
      </div>
    </aside>
  );
}
