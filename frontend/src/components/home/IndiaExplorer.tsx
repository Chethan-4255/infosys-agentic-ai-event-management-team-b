"use client";

import { useMemo, useRef, useState } from "react";
import Link from "next/link";
import { ArrowLeft, ArrowRight, ChevronRight } from "lucide-react";
import IndiaMap, { HOME_VIEW, MapPlace, MapShape, MapView, centredOn, project } from "./IndiaMap";
import Photo from "../ui/Photo";
import { CITY_COORDS, mapCity } from "../../data/cityCoords";
import { dateParts } from "../../lib/format";
import { useLoad } from "../../lib/useLoad";
import { EventItem, VenueItem } from "../../types";

// The state shapes are a large file, so they load on their own, after the page.
const loadShape = () => import("../../data/indiaStates.json").then((file) => file.default as unknown as MapShape);

interface Place extends MapPlace {
  events: EventItem[];
  venues: VenueItem[];
}

const count = (n: number, one: string, many: string) => `${n.toLocaleString("en-IN")} ${n === 1 ? one : many}`;

/**
 * One entry per city that has an upcoming event or a venue, placed on the map.
 * A city's dot sits where its venues are (their stored latitude and longitude). A city
 * whose venues have no position yet falls back to the table in cityCoords, and is left
 * off the map when it is not in that table either.
 */
function buildPlaces(shape: MapShape, events: EventItem[], venues: VenueItem[]): Place[] {
  type Gathering = Place & { latSum: number; lonSum: number; located: number };
  const byCity = new Map<string, Gathering>();
  const venueById = new Map(venues.map((venue) => [venue.id, venue]));

  const placeFor = (city: string | undefined, state: string | undefined) => {
    const raw = city?.trim();
    if (!raw) return null;
    const name = mapCity(raw) ?? raw;
    let place = byCity.get(name);
    if (!place) {
      place = {
        name,
        state: state || CITY_COORDS[name]?.state || "",
        x: 0,
        y: 0,
        eventCount: 0,
        venueCount: 0,
        events: [],
        venues: [],
        latSum: 0,
        lonSum: 0,
        located: 0,
      };
      byCity.set(name, place);
    }
    return place;
  };

  for (const venue of venues) {
    const place = placeFor(venue.city, venue.state);
    if (!place) continue;
    place.venues.push(venue);
    place.venueCount += 1;
    if (venue.latitude !== undefined && venue.longitude !== undefined) {
      place.latSum += venue.latitude;
      place.lonSum += venue.longitude;
      place.located += 1;
    }
  }
  for (const event of events) {
    if (event.status !== "UPCOMING") continue;
    const venue = venueById.get(event.venueId);
    const place = placeFor(venue?.city ?? event.city, venue?.state ?? event.state);
    if (place) {
      place.events.push(event);
      place.eventCount += 1;
    }
  }

  const placed: Place[] = [];
  for (const { latSum, lonSum, located, ...place } of byCity.values()) {
    const fallback = CITY_COORDS[place.name];
    const lat = located ? latSum / located : fallback?.lat;
    const lon = located ? lonSum / located : fallback?.lon;
    if (lat === undefined || lon === undefined) continue;
    placed.push({ ...place, ...project(shape, lat, lon) });
  }
  return placed.sort(
    (a, b) => b.eventCount - a.eventCount || b.venueCount - a.venueCount || a.name.localeCompare(b.name)
  );
}

interface IndiaExplorerProps {
  events: EventItem[];
  venues: VenueItem[];
  loading: boolean;
}

/** The map of India with a dot per city, and beside it the events and venues of the chosen city. */
export default function IndiaExplorer({ events, venues, loading }: IndiaExplorerProps) {
  const shape = useLoad("india-map", loadShape);
  const [view, setView] = useState<MapView>(HOME_VIEW);
  const [placeName, setPlaceName] = useState<string | null>(null);
  const [stateName, setStateName] = useState<string | null>(null);
  const [hot, setHot] = useState<string | null>(null);
  const panelRef = useRef<HTMLDivElement>(null);

  const places = useMemo(() => (shape.data ? buildPlaces(shape.data, events, venues) : []), [shape.data, events, venues]);
  const place = places.find((entry) => entry.name === placeName) ?? null;
  const listed = stateName ? places.filter((entry) => entry.state === stateName) : places;
  const onlineCount = events.filter((event) => event.status === "UPCOMING" && !event.city).length;

  // On a phone the list sits under the map, so bring it into view when a place is picked there.
  const showPanel = () => {
    if (window.matchMedia("(min-width: 1024px)").matches) return;
    requestAnimationFrame(() => panelRef.current?.scrollIntoView({ behavior: "smooth", block: "nearest" }));
  };
  const showAll = () => {
    setPlaceName(null);
    setStateName(null);
    setView(HOME_VIEW);
  };
  const openPlace = (name: string) => {
    const target = places.find((entry) => entry.name === name);
    if (!target || !shape.data) return;
    setPlaceName(name);
    setStateName(null);
    setView(centredOn(shape.data, target.x, target.y, 3.6));
    showPanel();
  };
  const openState = (name: string) => {
    const target = shape.data?.states.find((state) => state.name === name);
    if (!target || !shape.data) return;
    const [x, y, width, height] = target.box;
    // Fit the state in the frame with room around it. Small states stop at a sensible zoom.
    const zoom = Math.min(6, Math.max(1.5, Math.min(shape.data.width / (width * 1.7), shape.data.height / (height * 1.7))));
    setPlaceName(null);
    setStateName(name);
    setView(centredOn(shape.data, x + width / 2, y + height / 2, zoom));
    showPanel();
  };

  const ready = shape.data && !loading;

  return (
    <section
      className="mt-24 bg-night text-night-ink"
      onKeyDown={(event) => {
        if (event.key === "Escape" && (placeName || stateName || view.k > 1)) showAll();
      }}
    >
      <div className="wrap grid gap-10 py-16 lg:grid-cols-[minmax(0,1.08fr)_minmax(0,0.92fr)] lg:gap-16 lg:py-20">
        <div>
          {shape.data ? (
            <IndiaMap
              shape={shape.data}
              places={loading ? [] : places}
              view={view}
              onView={setView}
              activePlace={placeName}
              activeState={stateName}
              hotPlace={hot}
              onHot={setHot}
              onPlace={openPlace}
              onState={openState}
              onReset={showAll}
            />
          ) : (
            <div className="aspect-[1000/1129] rounded-card border border-white/10 bg-[#202328]" aria-hidden />
          )}
          {shape.error && <p className="mt-3 text-sm text-night-ink-2">The map could not be loaded. The list of cities still works.</p>}
        </div>

        {/* On wide screens this column takes the height of the map and scrolls inside it. */}
        <div className="relative">
          <div className="flex flex-col lg:absolute lg:inset-0">
            <h2 className="text-3xl text-white sm:text-4xl">Events across India</h2>
            <p className="mt-3 max-w-[44ch] text-night-ink-2">
              Pick a city on the map, or from the list, to see what is on there and where it is held.
            </p>

            <div ref={panelRef} className="night-scroll mt-8 min-h-0 flex-1 scroll-mt-24 lg:overflow-y-auto lg:pr-3" aria-live="polite">
              {!ready && (
                <div aria-hidden>
                  {[0, 1, 2, 3, 4].map((row) => (
                    <div key={row} className="h-[62px] border-b border-white/10 py-4">
                      <div className="h-5 w-1/2 rounded-control bg-night-2" />
                    </div>
                  ))}
                </div>
              )}

              {ready && place && (
                <div key={place.name} className="panel-in">
                  <button type="button" onClick={showAll} className="night-link inline-flex items-center gap-2 text-sm font-semibold">
                    <ArrowLeft className="h-4 w-4" aria-hidden /> All cities
                  </button>
                  <h3 className="mt-4 text-3xl text-white">{place.name}</h3>
                  <p className="num mt-1 text-night-ink-2">
                    {[place.state === place.name ? null : place.state, place.eventCount > 0 ? count(place.eventCount, "upcoming event", "upcoming events") : null, place.venueCount > 0 ? count(place.venueCount, "venue", "venues") : null]
                      .filter(Boolean)
                      .join(" · ")}
                  </p>

                  {place.events.length === 0 ? (
                    <p className="mt-6 border-y border-white/10 py-5 text-night-ink-2">
                      No upcoming events in {place.name} yet.{" "}
                      <Link href="/events" className="night-link font-semibold underline underline-offset-4">Browse all events</Link>
                    </p>
                  ) : (
                    <ul className="mt-6 border-t border-white/10">
                      {place.events.map((event, index) => {
                        const { weekday, day, month } = dateParts(event.date);
                        return (
                          <li key={event.id} className="rise-in border-b border-white/10" style={{ animationDelay: `${60 + index * 50}ms` }}>
                            <Link href={`/events/${event.id}`} className="group flex items-center gap-4 py-3.5">
                              <span className="relative h-16 w-24 shrink-0 overflow-hidden rounded-control bg-night-2">
                                {event.imageUrl && <Photo src={event.imageUrl} alt="" sizes="96px" />}
                              </span>
                              <span className="min-w-0 flex-1">
                                <span className="line-clamp-2 font-medium leading-snug text-white group-hover:underline group-hover:underline-offset-4">
                                  {event.title}
                                </span>
                                <span className="num mt-1 block text-sm text-night-ink-2">
                                  {weekday.slice(0, 3)} {day} {month} · {event.venue}
                                </span>
                              </span>
                              <ArrowRight className="h-4 w-4 shrink-0 text-night-ink-2" aria-hidden />
                            </Link>
                          </li>
                        );
                      })}
                    </ul>
                  )}

                  {place.venues.length > 0 && (
                    <div className="rise-in mt-8" style={{ animationDelay: `${110 + place.events.length * 50}ms` }}>
                      <h4 className="text-sm font-semibold text-night-ink-2">Venues in {place.name}</h4>
                      <ul className="mt-2">
                        {place.venues.map((venue) => (
                          <li key={venue.id} className="flex items-baseline justify-between gap-4 border-b border-white/10 py-3">
                            <span className="min-w-0 text-[15px] text-night-ink">{venue.name}</span>
                            <span className="num shrink-0 text-sm text-night-ink-2">Holds {venue.capacity.toLocaleString("en-IN")}</span>
                          </li>
                        ))}
                      </ul>
                      <Link
                        href={`/venues?state=${encodeURIComponent(place.state)}`}
                        className="night-link mt-4 inline-flex items-center gap-1.5 text-sm font-semibold"
                      >
                        All venues in {place.state} <ArrowRight className="h-4 w-4" aria-hidden />
                      </Link>
                    </div>
                  )}
                </div>
              )}

              {ready && !place && (
                <div key={stateName ?? "all"} className="panel-in">
                  {stateName && (
                    <>
                      <button type="button" onClick={showAll} className="night-link inline-flex items-center gap-2 text-sm font-semibold">
                        <ArrowLeft className="h-4 w-4" aria-hidden /> All cities
                      </button>
                      <h3 className="mb-4 mt-4 text-3xl text-white">{stateName}</h3>
                    </>
                  )}

                  {listed.length === 0 ? (
                    <p className="border-y border-white/10 py-5 text-night-ink-2">
                      Nothing is listed in {stateName} yet.{" "}
                      <Link href="/events" className="night-link font-semibold underline underline-offset-4">Browse all events</Link>
                    </p>
                  ) : (
                    <ul className="border-t border-white/10">
                      {listed.map((entry, index) => (
                        <li key={entry.name} className="rise-in border-b border-white/10" style={{ animationDelay: `${Math.min(index, 10) * 30}ms` }}>
                          <button
                            type="button"
                            onClick={() => openPlace(entry.name)}
                            onMouseEnter={() => setHot(entry.name)}
                            onMouseLeave={() => setHot(null)}
                            onFocus={() => setHot(entry.name)}
                            onBlur={() => setHot(null)}
                            className="group flex w-full items-center gap-4 py-3.5 text-left"
                          >
                            <span className="min-w-0 flex-1">
                              <span className="block font-medium text-white">{entry.name}</span>
                              <span className="block text-sm text-night-ink-2">{entry.state}</span>
                            </span>
                            <span className="num shrink-0 text-right text-sm text-night-ink-2">
                              {entry.eventCount > 0 ? count(entry.eventCount, "event", "events") : count(entry.venueCount, "venue", "venues")}
                            </span>
                            <ChevronRight className="h-4 w-4 shrink-0 text-night-ink-2 transition-transform duration-150 ease-out group-hover:translate-x-0.5" aria-hidden />
                          </button>
                        </li>
                      ))}
                    </ul>
                  )}

                  {!stateName && onlineCount > 0 && (
                    <p className="mt-5 text-sm text-night-ink-2">
                      {count(onlineCount, "more event is", "more events are")} online.{" "}
                      <Link href="/events" className="night-link font-semibold underline underline-offset-4">See all events</Link>
                    </p>
                  )}
                </div>
              )}
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}
