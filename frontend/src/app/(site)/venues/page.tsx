"use client";

import { Suspense, useMemo, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { Search } from "lucide-react";
import VenueCard from "../../../components/venues/VenueCard";
import { getAllVenues } from "../../../services/eventService";
import { useLoad } from "../../../lib/useLoad";

function VenueList() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const state = searchParams.get("state") ?? "ALL";
  const { data, loading, error, reload } = useLoad("venues", getAllVenues);
  const [search, setSearch] = useState("");

  const states = useMemo(() => [...new Set((data ?? []).map((venue) => venue.state))], [data]);

  const filtered = useMemo(() => {
    const query = search.trim().toLowerCase();
    return (data ?? []).filter(
      (venue) =>
        (state === "ALL" || venue.state === state) &&
        (query === "" || venue.name.toLowerCase().includes(query) || venue.city.toLowerCase().includes(query))
    );
  }, [data, state, search]);

  // The chosen state lives in the URL, so a filtered list can be shared or bookmarked.
  const setState = (value: string) =>
    router.replace(value === "ALL" ? "/venues" : `/venues?state=${encodeURIComponent(value)}`, { scroll: false });

  return (
    <>
      <div className="mt-8 grid gap-4 border-y border-line py-5 sm:grid-cols-[1.6fr_1fr]">
        <div>
          <label htmlFor="venue-search" className="label">Search</label>
          <div className="relative">
            <Search className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-3" aria-hidden />
            <input
              id="venue-search"
              type="search"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Venue or city"
              className="field pl-10"
            />
          </div>
        </div>
        <div>
          <label htmlFor="venue-state" className="label">State</label>
          <select id="venue-state" value={state} onChange={(e) => setState(e.target.value)} className="field">
            <option value="ALL">All states</option>
            {states.map((name) => (
              <option key={name} value={name}>{name}</option>
            ))}
          </select>
        </div>
      </div>

      <p className="num mt-5 text-[15px] text-ink-3" aria-live="polite">
        {loading ? "Loading venues" : `${filtered.length} ${filtered.length === 1 ? "venue" : "venues"}`}
      </p>

      {error && (
        <div className="card mt-6 p-8">
          <h2 className="text-xl font-medium">Venues could not be loaded</h2>
          <p className="mt-2 text-ink-2">{error}</p>
          <button type="button" onClick={reload} className="btn btn-secondary mt-5">Try again</button>
        </div>
      )}

      <div className="mt-4 grid gap-6 sm:grid-cols-2 lg:grid-cols-3">
        {loading && [0, 1, 2, 3, 4, 5].map((card) => <div key={card} className="skeleton h-64" aria-hidden />)}
        {filtered.map((venue) => (
          <VenueCard key={venue.id} venue={venue} />
        ))}
      </div>

      {!loading && !error && filtered.length === 0 && (
        <div className="card mt-2 p-10 text-center">
          <h2 className="text-xl font-medium">No venues match</h2>
          <p className="mt-2 text-ink-2">Try another name or city, or look at all states.</p>
          <button
            type="button"
            onClick={() => {
              setSearch("");
              setState("ALL");
            }}
            className="btn btn-secondary mt-5"
          >
            Show all venues
          </button>
        </div>
      )}
    </>
  );
}

export default function VenuesPage() {
  return (
    <div className="wrap pt-12">
      <h1 className="text-4xl sm:text-5xl">Venues</h1>
      <p className="mt-3 max-w-[60ch] text-ink-2">
        Convention centres, campuses and auditoriums where events are held, with capacity and facilities.
      </p>
      <Suspense fallback={<div className="skeleton mt-8 h-24 w-full" aria-hidden />}>
        <VenueList />
      </Suspense>
    </div>
  );
}
