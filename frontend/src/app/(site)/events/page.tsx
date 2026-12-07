"use client";

import { useMemo, useState } from "react";
import { Search } from "lucide-react";
import EventCard, { EventCardSkeleton } from "../../../components/events/EventCard";
import { getAllEvents } from "../../../services/eventService";
import { categoryLabel } from "../../../lib/format";
import { useLoad } from "../../../lib/useLoad";

type When = "UPCOMING" | "COMPLETED" | "ALL";
type Sort = "DATE" | "SEATS";

export default function EventsPage() {
  const { data, loading, error, reload } = useLoad("events", getAllEvents);
  const [search, setSearch] = useState("");
  const [category, setCategory] = useState("ALL");
  const [city, setCity] = useState("ALL");
  const [when, setWhen] = useState<When>("UPCOMING");
  const [sort, setSort] = useState<Sort>("DATE");

  // The types and cities to choose from are the ones the events really have.
  const categories = useMemo(() => [...new Set((data ?? []).map((event) => event.category))].sort(), [data]);
  const cities = useMemo(
    () => [...new Set((data ?? []).map((event) => event.city).filter((name): name is string => Boolean(name)))].sort(),
    [data]
  );

  const filtered = useMemo(() => {
    const query = search.trim().toLowerCase();
    const list = (data ?? []).filter(
      (event) =>
        (query === "" ||
          event.title.toLowerCase().includes(query) ||
          event.venue.toLowerCase().includes(query) ||
          event.description.toLowerCase().includes(query)) &&
        (category === "ALL" || event.category === category) &&
        (city === "ALL" || event.city === city) &&
        (when === "ALL" ? event.status !== "CANCELLED" : event.status === when)
    );
    if (sort === "SEATS") return [...list].sort((a, b) => b.seatsLeft - a.seatsLeft);
    return list;
  }, [data, search, category, city, when, sort]);

  const filtersChanged = search !== "" || category !== "ALL" || city !== "ALL" || when !== "UPCOMING";
  const reset = () => {
    setSearch("");
    setCategory("ALL");
    setCity("ALL");
    setWhen("UPCOMING");
    setSort("DATE");
  };

  return (
    <div className="wrap pt-12">
      <h1 className="text-4xl sm:text-5xl">Events</h1>
      <p className="mt-3 max-w-[60ch] text-ink-2">Hackathons, ideathons, workshops and AI events you can register for.</p>

      <div className="mt-8 grid grid-cols-2 gap-4 border-y border-line py-5 lg:grid-cols-[1.6fr_1fr_1fr_1fr_1fr]">
        <div className="col-span-2 lg:col-span-1">
          <label htmlFor="event-search" className="label">Search</label>
          <div className="relative">
            <Search className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-3" aria-hidden />
            <input
              id="event-search"
              type="search"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Event or venue name"
              className="field pl-10"
            />
          </div>
        </div>
        <div>
          <label htmlFor="event-category" className="label">Type</label>
          <select id="event-category" value={category} onChange={(e) => setCategory(e.target.value)} className="field">
            <option value="ALL">All types</option>
            {categories.map((c) => (
              <option key={c} value={c}>{categoryLabel(c)}</option>
            ))}
          </select>
        </div>
        <div>
          <label htmlFor="event-city" className="label">City</label>
          <select id="event-city" value={city} onChange={(e) => setCity(e.target.value)} className="field">
            <option value="ALL">All cities</option>
            {cities.map((name) => (
              <option key={name} value={name}>{name}</option>
            ))}
          </select>
        </div>
        <div>
          <label htmlFor="event-when" className="label">Show</label>
          <select id="event-when" value={when} onChange={(e) => setWhen(e.target.value as When)} className="field">
            <option value="UPCOMING">Upcoming</option>
            <option value="COMPLETED">Past</option>
            <option value="ALL">Upcoming and past</option>
          </select>
        </div>
        <div>
          <label htmlFor="event-sort" className="label">Sort by</label>
          <select id="event-sort" value={sort} onChange={(e) => setSort(e.target.value as Sort)} className="field">
            <option value="DATE">Date</option>
            <option value="SEATS">Most seats left</option>
          </select>
        </div>
      </div>

      <div className="mt-5 flex min-h-9 items-center justify-between">
        <p className="num text-[15px] text-ink-3" aria-live="polite">
          {loading ? "Loading events" : `${filtered.length} ${filtered.length === 1 ? "event" : "events"}`}
        </p>
        {filtersChanged && (
          <button type="button" onClick={reset} className="link text-[15px]">
            Clear filters
          </button>
        )}
      </div>

      {error && (
        <div className="card mt-6 p-8">
          <h2 className="text-xl font-medium">Events could not be loaded</h2>
          <p className="mt-2 text-ink-2">{error}</p>
          <button type="button" onClick={reload} className="btn btn-secondary mt-5">Try again</button>
        </div>
      )}

      <div className="mt-4 grid gap-6 sm:grid-cols-2 lg:grid-cols-3">
        {loading && [0, 1, 2, 3, 4, 5].map((card) => <EventCardSkeleton key={card} />)}
        {filtered.map((event) => (
          <EventCard key={event.id} event={event} />
        ))}
      </div>

      {!loading && !error && filtered.length === 0 && (
        <div className="card mt-2 p-10 text-center">
          <h2 className="text-xl font-medium">No events match these filters</h2>
          <p className="mt-2 text-ink-2">Try a different search, or clear the filters to see every upcoming event.</p>
          <button type="button" onClick={reset} className="btn btn-secondary mt-5">Clear filters</button>
        </div>
      )}
    </div>
  );
}
