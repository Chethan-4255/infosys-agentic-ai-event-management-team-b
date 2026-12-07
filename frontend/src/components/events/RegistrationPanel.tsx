"use client";

import { useState } from "react";
import Link from "next/link";
import { CircleCheck } from "lucide-react";
import { EventItem, RegistrationItem } from "../../types";
import { useAuth } from "../../context/AuthContext";
import { announceDataChanged } from "../../services/apiClient";
import { cancelRegistration, getRegistrationForEvent, registerForEvent } from "../../services/registrationService";
import { isOpen, seatsLabel } from "../../lib/format";
import { useLoad } from "../../lib/useLoad";

/**
 * The registration box on an event page. Anyone can see how many seats are left.
 * A visitor who is not logged in is sent to log in or sign up first, and comes
 * straight back to this event afterwards. Registration is free: one seat per account.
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

  const registration = existing.data;
  const seats = seatsLabel(event);
  const returnTo = encodeURIComponent(`/events/${event.id}`);

  const handleRegister = async () => {
    setBusy(true);
    setError("");
    try {
      await registerForEvent(event.id);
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
      <p className="mt-1 text-[15px] text-ink-3">Free to register, one seat per account</p>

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
        ) : !isOpen(event) ? (
          <p className="text-ink-2">
            {event.status === "CANCELLED"
              ? "This event was cancelled by the host."
              : event.status === "COMPLETED"
                ? "This event has ended."
                : "Every seat for this event is taken."}{" "}
            <Link href="/events" className="link">See other events</Link>
          </p>
        ) : user ? (
          <div>
            <p className="text-[15px] text-ink-2">
              Registering as <span className="font-semibold text-ink">{user.name}</span> ({user.email})
            </p>
            <button type="button" onClick={handleRegister} disabled={busy} className="btn btn-primary btn-block mt-4">
              {busy ? "Registering…" : "Register for this event"}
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
