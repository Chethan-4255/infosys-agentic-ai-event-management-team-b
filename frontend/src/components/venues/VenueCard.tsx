import { ArrowUpRight, Users } from "lucide-react";
import Photo from "../ui/Photo";
import { VenueItem } from "../../types";

export default function VenueCard({ venue }: { venue: VenueItem }) {
  return (
    <article className="card flex h-full flex-col overflow-hidden">
      {venue.imageUrl && (
        <div className="relative aspect-[16/9] overflow-hidden bg-paper">
          <Photo src={venue.imageUrl} alt="" sizes="(min-width: 1024px) 380px, (min-width: 640px) 50vw, 100vw" />
        </div>
      )}

      <div className="flex flex-1 flex-col p-5">
        <p className="text-[15px] text-ink-3">
          {[venue.city, venue.state].filter(Boolean).join(", ")}
        </p>
        <h3 className="mt-1.5 text-xl font-medium">{venue.name}</h3>
        <p className="mt-2 text-[15px] text-ink-2">{venue.address}</p>

        <p className="num mt-5 flex items-center gap-2 font-semibold">
          <Users className="h-4 w-4" aria-hidden />
          Holds {venue.capacity.toLocaleString("en-IN")} people
        </p>

        {venue.facilities.length > 0 && (
          <ul className="mt-4 flex flex-wrap gap-2">
            {venue.facilities.map((facility) => (
              <li key={facility} className="badge">{facility}</li>
            ))}
          </ul>
        )}

        <div className="mt-auto pt-5">
          <div className="flex items-center justify-between border-t border-line pt-4 text-[15px]">
            <span className="num text-ink-2">
              {venue.upcomingEventsCount === 0
                ? "No upcoming events"
                : `${venue.upcomingEventsCount} upcoming ${venue.upcomingEventsCount === 1 ? "event" : "events"}`}
            </span>
            <a href={venue.mapUrl} target="_blank" rel="noreferrer" className="link inline-flex items-center gap-1">
              Open in Maps <ArrowUpRight className="h-4 w-4" aria-hidden />
            </a>
          </div>
        </div>
      </div>
    </article>
  );
}
