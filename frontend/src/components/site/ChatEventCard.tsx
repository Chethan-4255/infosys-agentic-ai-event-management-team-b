import Link from "next/link";
import Photo from "../ui/Photo";
import { DateBlock } from "../events/EventCard";
import { EventItem } from "../../types";
import { eventPriceLabel, isOpen, seatsLabel, timeRange } from "../../lib/format";

/**
 * An event the assistant talked about, shown under its reply: the picture, title, date,
 * place and seats. The card opens the event page. When `onRegister` is given and the
 * event is open, a button asks the assistant to register the visitor; once this chat
 * has registered them (`registered`), the card says so instead.
 */
export default function ChatEventCard({
  event,
  registered = false,
  onRegister,
}: {
  event: EventItem;
  registered?: boolean;
  onRegister?: (event: EventItem) => void;
}) {
  const seats = seatsLabel(event);
  const price = eventPriceLabel(event);
  const place = event.city ? `${event.venue}, ${event.city}` : event.venue;

  return (
    <div className="flex items-stretch overflow-hidden rounded-control border border-line bg-surface transition-colors duration-150 hover:border-ink-3">
      <Link href={`/events/${event.id}`} className="flex min-w-0 flex-1 gap-3 p-2">
        <div className="relative flex h-[72px] w-[88px] shrink-0 items-center justify-center overflow-hidden rounded-[8px] bg-paper">
          {event.imageUrl ? <Photo src={event.imageUrl} alt="" sizes="88px" /> : <DateBlock date={event.date} muted={event.status !== "UPCOMING"} />}
        </div>
        <div className="min-w-0 flex-1 py-0.5">
          <p className="line-clamp-2 text-[14px] font-semibold leading-snug text-ink">{event.title}</p>
          <p className="num mt-0.5 truncate text-[13px] text-ink-2">
            {event.date}, {timeRange(event.startTime, event.endTime)}
          </p>
          <p className="truncate text-[13px] text-ink-3">{place}</p>
          <p
            className={`num mt-0.5 text-[12px] font-semibold ${
              seats.tone === "warn" ? "text-warn" : seats.tone === "muted" ? "text-ink-3" : "text-ok"
            }`}
          >
            {seats.text}
            {event.status === "UPCOMING" && price && <span className="font-normal text-ink-2"> · {price}</span>}
          </p>
        </div>
      </Link>
      {registered ? (
        <span className="flex shrink-0 items-center border-l border-line px-3 text-[13px] font-semibold text-ok">Registered</span>
      ) : onRegister && isOpen(event) ? (
        <button
          type="button"
          onClick={() => onRegister(event)}
          className="shrink-0 border-l border-line px-3 text-[13px] font-semibold text-accent hover:bg-paper"
        >
          Register
        </button>
      ) : null}
    </div>
  );
}
