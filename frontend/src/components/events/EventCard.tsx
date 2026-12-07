import Link from "next/link";
import { MapPin } from "lucide-react";
import Photo from "../ui/Photo";
import { EventItem } from "../../types";
import { categoryLabel, dateParts, eventPriceLabel, seatsLabel } from "../../lib/format";

/** The date of an event as a small calendar block. Used on rows and where an event has no picture. */
export function DateBlock({ date, muted = false }: { date: string; muted?: boolean }) {
  const { day, month } = dateParts(date);
  return (
    <div
      className={`num flex h-14 w-14 shrink-0 flex-col items-center justify-center rounded-control border ${
        muted ? "border-line text-ink-3" : "border-ink text-ink"
      }`}
    >
      <span className="text-[13px] font-semibold leading-none">{month}</span>
      <span className="mt-1 font-display text-xl font-semibold leading-none">{day}</span>
    </div>
  );
}

/**
 * The picture of an event, cropped to whatever shape the parent gives it.
 * An event without a picture shows its date on a dark block instead.
 */
export function EventPhoto({
  event,
  sizes,
  eager = false,
  className = "",
}: {
  event: EventItem;
  sizes: string;
  eager?: boolean;
  className?: string;
}) {
  if (event.imageUrl) {
    return <Photo src={event.imageUrl} alt="" sizes={sizes} eager={eager} className={className} />;
  }
  const { day, month } = dateParts(event.date);
  return (
    <div className="num flex h-full w-full flex-col items-center justify-center bg-night text-night-ink">
      <span className="font-display text-5xl font-semibold leading-none">{day}</span>
      <span className="mt-2 text-[15px] font-semibold text-night-ink-2">{month}</span>
    </div>
  );
}

export default function EventCard({ event }: { event: EventItem }) {
  const seats = seatsLabel(event);
  const ended = event.status !== "UPCOMING";
  const { weekday, day, month } = dateParts(event.date);

  return (
    <Link
      href={`/events/${event.id}`}
      className="card group flex h-full flex-col overflow-hidden transition-colors duration-150 hover:border-ink-3"
    >
      <div className="relative aspect-[16/10] overflow-hidden bg-paper">
        <EventPhoto
          event={event}
          sizes="(min-width: 1024px) 380px, (min-width: 640px) 50vw, 100vw"
          className={`transition-transform duration-300 ease-out group-hover:scale-[1.03] ${ended ? "grayscale" : ""}`}
        />
        <span className="badge absolute left-3 top-3 bg-surface text-ink">{categoryLabel(event.category)}</span>
      </div>

      <div className="flex flex-1 flex-col p-5">
        <p className={`num text-sm font-semibold ${ended ? "text-ink-3" : "text-accent-strong"}`}>
          {weekday.slice(0, 3)}, {day} {month}
        </p>
        <h3 className="mt-1.5 line-clamp-2 text-xl font-medium">{event.title}</h3>

        <p className="mt-3 flex items-start gap-2 text-[15px] text-ink-2">
          <MapPin className="mt-0.5 h-4 w-4 shrink-0" aria-hidden />
          <span className="line-clamp-1">{event.city ? `${event.venue}, ${event.city}` : event.venue}</span>
        </p>

        <div className="mt-auto flex items-center justify-between pt-5 text-[15px]">
          <span className="font-semibold">
            {ended ? "Closed" : event.seatsLeft > 0 ? <span className="num">{eventPriceLabel(event)}</span> : "No seats left"}
          </span>
          <span
            className={`num ${
              seats.tone === "warn" ? "font-semibold text-warn" : seats.tone === "muted" ? "text-ink-3" : "text-ink-2"
            }`}
          >
            {seats.text}
          </span>
        </div>
      </div>
    </Link>
  );
}

/** Placeholder with the same size as a card, shown while events load. */
export function EventCardSkeleton() {
  return (
    <div className="card overflow-hidden" aria-hidden>
      <div className="aspect-[16/10] bg-[#e6e6e1]" />
      <div className="p-5">
        <div className="skeleton h-4 w-24" />
        <div className="skeleton mt-3 h-6 w-4/5" />
        <div className="skeleton mt-4 h-4 w-2/3" />
        <div className="skeleton mt-6 h-5 w-1/2" />
      </div>
    </div>
  );
}
