"use client";

import { use } from "react";
import Link from "next/link";
import { ArrowLeft } from "lucide-react";
import RegistrationPanel from "./RegistrationPanel";
import { EventPhoto } from "./EventCard";
import { getEventById } from "../../services/eventService";
import { getEventRules } from "../../services/knowledgeService";
import { categoryLabel, longDate, timeRange } from "../../lib/format";
import { useLoad } from "../../lib/useLoad";

export function EventDetailSkeleton() {
  return (
    <div className="wrap grid gap-10 pt-10 lg:grid-cols-12" aria-hidden>
      <div className="aspect-[16/9] rounded-card bg-[#e6e6e1] sm:aspect-[21/9] lg:col-span-12" />
      <div className="lg:col-span-7">
        <div className="skeleton h-5 w-28" />
        <div className="skeleton mt-6 h-12 w-full" />
        <div className="skeleton mt-3 h-12 w-2/3" />
        <div className="skeleton mt-8 h-5 w-full" />
        <div className="skeleton mt-2 h-5 w-4/5" />
      </div>
      <div className="lg:col-span-5">
        <div className="skeleton h-56 w-full" />
      </div>
    </div>
  );
}

export default function EventDetail({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  const { data: event, loading } = useLoad(`event-${id}`, () => getEventById(id));
  const rules = useLoad(`event-rules-${id}`, () => getEventRules(id));

  if (loading) return <EventDetailSkeleton />;

  if (!event) {
    return (
      <div className="wrap pt-16">
        <div className="card mx-auto max-w-xl p-10 text-center">
          <h1 className="text-2xl">We could not find that event</h1>
          <p className="mt-2 text-ink-2">It may have been removed, or the link is wrong.</p>
          <Link href="/events" className="btn btn-primary mt-6">Browse events</Link>
        </div>
      </div>
    );
  }

  const taken = event.totalSeats - event.seatsLeft;
  const filledPercent = Math.round((taken / event.totalSeats) * 100);

  return (
    <div className="wrap pt-10">
      <Link href="/events" className="inline-flex items-center gap-2 text-[15px] font-medium text-ink-2 hover:text-ink">
        <ArrowLeft className="h-4 w-4" aria-hidden /> All events
      </Link>

      <div className="relative mt-6 aspect-[16/9] overflow-hidden rounded-card bg-paper sm:aspect-[21/9]">
        <EventPhoto
          event={event}
          eager
          sizes="(min-width: 1280px) 1120px, 100vw"
          className={event.status === "UPCOMING" ? "" : "grayscale"}
        />
      </div>

      <div className="mt-10 grid gap-10 lg:grid-cols-12 lg:gap-16">
        <div className="lg:col-span-7">
          <p className="text-[15px] text-ink-3">
            {categoryLabel(event.category)}
            {event.organizer ? ` · by ${event.organizer}` : ""}
          </p>
          <h1 className="mt-3 text-4xl sm:text-5xl">{event.title}</h1>
          <p className="mt-6 max-w-[64ch] text-lg text-ink-2">{event.description}</p>

          <dl className="mt-10 border-t border-ink">
            {[
              ["Date", longDate(event.date)],
              ["Time", timeRange(event.startTime, event.endTime)],
              ["Venue", event.venue],
              ["Address", event.address],
            ].map(([term, value]) => (
              <div key={term} className="grid grid-cols-[120px_1fr] gap-4 border-b border-line py-4">
                <dt className="text-ink-3">{term}</dt>
                <dd className="font-medium">{value}</dd>
              </div>
            ))}
            <div className="grid grid-cols-[120px_1fr] gap-4 border-b border-line py-4">
              <dt className="text-ink-3">Seats</dt>
              <dd>
                <p className="num font-medium">
                  {taken.toLocaleString("en-IN")} of {event.totalSeats.toLocaleString("en-IN")} taken
                </p>
                <div
                  className="mt-2 h-1.5 w-full max-w-xs overflow-hidden rounded-full bg-line"
                  role="progressbar"
                  aria-valuenow={filledPercent}
                  aria-valuemin={0}
                  aria-valuemax={100}
                  aria-label="Seats taken"
                >
                  <div className="h-full bg-ink" style={{ width: `${filledPercent}%` }} />
                </div>
              </dd>
            </div>
          </dl>

          {rules.data && rules.data.length > 0 && (
            <section className="mt-12" aria-labelledby="event-rules">
              <h2 id="event-rules" className="text-2xl">Rules for this event</h2>
              <p className="mt-1 text-ink-3">From the organiser and the venue. You can also ask the assistant about them.</p>
              <div className="mt-5 space-y-3">
                {rules.data.map((rule) => (
                  <details key={rule.id} className="group rounded-card border border-line bg-surface p-4">
                    <summary className="flex cursor-pointer list-none items-baseline justify-between gap-3 [&::-webkit-details-marker]:hidden">
                      <span className="font-medium">{rule.title}</span>
                      <span className="shrink-0 text-sm text-ink-3">{rule.appliesTo.startsWith("Venue") ? "Venue rule" : "Event rule"}</span>
                    </summary>
                    <p className="mt-3 text-[15px] text-ink-2">{rule.text}</p>
                  </details>
                ))}
              </div>
            </section>
          )}
        </div>

        <div className="lg:col-span-5">
          <div className="lg:sticky lg:top-24">
            <RegistrationPanel event={event} />
          </div>
        </div>
      </div>
    </div>
  );
}
