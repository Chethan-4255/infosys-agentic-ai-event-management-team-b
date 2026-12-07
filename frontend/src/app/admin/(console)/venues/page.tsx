"use client";

import { useState } from "react";
import { MapPin, Search } from "lucide-react";
import PolicyManager from "../../../../components/admin/PolicyManager";
import { announceDataChanged } from "../../../../services/apiClient";
import { createVenue, getAllVenues, updateVenue } from "../../../../services/eventService";
import { useLoad } from "../../../../lib/useLoad";
import { VenueItem } from "../../../../types";

const EMPTY = { name: "", street: "", city: "", state: "", capacity: "200", amenities: "", isActive: true };
type Values = typeof EMPTY;

/** "Knowledge City, Raidurg, Hyderabad, Telangana" back into the form's street, city and state. */
function valuesOf(venue: VenueItem): Values {
  const parts = venue.address.split(",").map((part) => part.trim()).filter(Boolean);
  const state = parts.length >= 2 ? parts[parts.length - 1] : "";
  const city = parts.length >= 2 ? parts[parts.length - 2] : parts[0] ?? "";
  return {
    name: venue.name,
    street: parts.slice(0, Math.max(0, parts.length - 2)).join(", "),
    city,
    state,
    capacity: String(venue.capacity),
    amenities: venue.facilities.join(", "),
    isActive: venue.isActive,
  };
}

function onMap(venue: VenueItem) {
  return venue.latitude !== undefined && venue.longitude !== undefined;
}

/** Hosts add and change venues here. A venue's map position is found from its address. */
export default function AdminVenuesPage() {
  const loaded = useLoad("admin-venues", () => getAllVenues(true));
  // The venue being changed, "new" while adding one, or null when the form is closed.
  const [editing, setEditing] = useState<VenueItem | "new" | null>(null);
  const [values, setValues] = useState<Values>(EMPTY);
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [saving, setSaving] = useState(false);
  const [notice, setNotice] = useState("");
  const [search, setSearch] = useState("");

  const venues = loaded.data ?? [];
  const query = search.trim().toLowerCase();
  const shown = venues.filter(
    (venue) => query === "" || [venue.name, venue.address].some((text) => text.toLowerCase().includes(query))
  );
  const set = (field: keyof Values) => (e: React.ChangeEvent<HTMLInputElement>) =>
    setValues((previous) => ({ ...previous, [field]: field === "isActive" ? e.target.checked : e.target.value }));

  const open = (venue: VenueItem | "new") => {
    setEditing(venue);
    setValues(venue === "new" ? EMPTY : valuesOf(venue));
    setErrors({});
    setNotice("");
    window.scrollTo({ top: 0, behavior: "smooth" });
  };

  const close = () => {
    setEditing(null);
    setErrors({});
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    const capacity = Number(values.capacity);
    const found: Record<string, string> = {};
    if (!values.name.trim()) found.name = "Enter the venue's name.";
    if (!values.city.trim()) found.city = "Enter the city.";
    if (!values.state.trim()) found.state = "Enter the state.";
    if (!Number.isInteger(capacity) || capacity < 1) found.capacity = "Enter a whole number, 1 or more.";
    setErrors(found);
    if (Object.keys(found).length > 0) return;

    const input = {
      name: values.name.trim(),
      location: [values.street, values.city, values.state].map((part) => part.trim()).filter(Boolean).join(", "),
      capacity,
      amenities: values.amenities.split(",").map((item) => item.trim()).filter(Boolean),
      isActive: values.isActive,
    };
    setSaving(true);
    try {
      const saved = editing && editing !== "new" ? await updateVenue(editing.id, input) : await createVenue(input);
      setNotice(
        onMap(saved)
          ? `${saved.name} is saved and shown on the map.`
          : `${saved.name} is saved, but its address could not be found on the map. Check the street and city, then save again.`
      );
      setEditing(null);
      announceDataChanged();
    } catch (error) {
      setErrors({ form: error instanceof Error ? error.message : "The venue could not be saved. Please try again." });
    } finally {
      setSaving(false);
    }
  };

  return (
    <>
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-3xl">Venues</h1>
          <p className="mt-1 max-w-[62ch] text-ink-2">
            Add the halls events can be held in. Each venue is placed on the map on the home page by its address, so there
            is nothing to place by hand.
          </p>
        </div>
        {editing === null && (
          <button type="button" onClick={() => open("new")} className="btn btn-primary btn-sm">Add venue</button>
        )}
      </div>

      {notice && (
        <p className="card mt-6 px-5 py-3 text-[15px]" role="status">{notice}</p>
      )}

      {editing !== null && (
        <form onSubmit={handleSubmit} noValidate className="card mt-6 p-6">
          <h2 className="text-xl font-medium">{editing === "new" ? "New venue" : `Change ${editing.name}`}</h2>
          <div className="mt-5 grid gap-x-5 sm:grid-cols-2">
            <div className="sm:col-span-2">
              <label htmlFor="venue-name" className="label">Name</label>
              <input id="venue-name" value={values.name} onChange={set("name")} aria-invalid={Boolean(errors.name)} className="field" />
              <p className="field-error">{errors.name}</p>
            </div>
            <div className="sm:col-span-2">
              <label htmlFor="venue-street" className="label">Street and area</label>
              <input id="venue-street" value={values.street} onChange={set("street")} placeholder="Knowledge City, Raidurg" className="field" />
              <p className="field-error" />
            </div>
            <div>
              <label htmlFor="venue-city" className="label">City</label>
              <input id="venue-city" value={values.city} onChange={set("city")} aria-invalid={Boolean(errors.city)} placeholder="Hyderabad" className="field" />
              <p className="field-error">{errors.city}</p>
            </div>
            <div>
              <label htmlFor="venue-state" className="label">State</label>
              <input id="venue-state" value={values.state} onChange={set("state")} aria-invalid={Boolean(errors.state)} placeholder="Telangana" className="field" />
              <p className="field-error">{errors.state}</p>
            </div>
            <div>
              <label htmlFor="venue-capacity" className="label">Holds up to</label>
              <input id="venue-capacity" type="number" min={1} inputMode="numeric" value={values.capacity} onChange={set("capacity")} aria-invalid={Boolean(errors.capacity)} className="field" />
              <p className="field-error">{errors.capacity}</p>
            </div>
            <div>
              <label htmlFor="venue-amenities" className="label">Facilities</label>
              <input id="venue-amenities" value={values.amenities} onChange={set("amenities")} placeholder="Wi-Fi, Projector, Parking" className="field" />
              <p className="hint">Separate them with commas.</p>
            </div>
            <label className="mt-1 flex items-center gap-2 text-[15px] sm:col-span-2">
              <input type="checkbox" checked={values.isActive} onChange={set("isActive")} className="h-4 w-4 accent-[var(--color-accent)]" />
              Open for new events
            </label>
          </div>
          <p className="field-error" role="alert">{errors.form}</p>
          <div className="mt-2 flex gap-2">
            <button type="submit" disabled={saving} className="btn btn-primary">
              {saving ? "Saving and finding it on the map…" : editing === "new" ? "Add venue" : "Save changes"}
            </button>
            <button type="button" onClick={close} disabled={saving} className="btn btn-secondary">Discard</button>
          </div>
        </form>
      )}

      {editing !== null && editing !== "new" && (
        <section className="card mt-6 p-6" aria-labelledby="venue-policies">
          <h2 id="venue-policies" className="text-xl font-medium">Policies for {editing.name}</h2>
          <p className="mt-1 text-[15px] text-ink-2">
            Rules about the building, such as parking, entry, ID checks or food. They apply to every event held here, so they
            are written once.
          </p>
          <div className="mt-5">
            <PolicyManager key={editing.id} scope={{ venueId: editing.id }} emptyText="This venue has no rules of its own yet." />
          </div>
        </section>
      )}

      <div className="mt-6 max-w-md">
        <label htmlFor="venue-search" className="label">Search</label>
        <div className="relative">
          <Search className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-3" aria-hidden />
          <input id="venue-search" type="search" value={search} onChange={(e) => setSearch(e.target.value)} placeholder="Name, area or city" className="field pl-10" />
        </div>
      </div>

      {loaded.error && (
        <div className="card mt-6 p-6" role="alert">
          <p className="font-medium">Venues could not be loaded</p>
          <p className="mt-1 text-ink-2">{loaded.error}</p>
          <button type="button" onClick={loaded.reload} className="btn btn-secondary btn-sm mt-4">Try again</button>
        </div>
      )}

      <div className="card mt-6 overflow-x-auto">
        <table className="tbl">
          <thead>
            <tr>
              <th>Venue</th>
              <th>Holds</th>
              <th>Upcoming events</th>
              <th>Map</th>
              <th>Status</th>
              <th><span className="sr-only">Change</span></th>
            </tr>
          </thead>
          <tbody>
            {loaded.loading && (
              <tr><td colSpan={6}><div className="skeleton h-6 w-full" aria-hidden /></td></tr>
            )}
            {shown.map((venue) => (
              <tr key={venue.id}>
                <td>
                  <span className="font-medium">{venue.name}</span>
                  <span className="block text-sm text-ink-3">{venue.address}</span>
                </td>
                <td className="num whitespace-nowrap">{venue.capacity.toLocaleString("en-IN")}</td>
                <td className="num">{venue.upcomingEventsCount}</td>
                <td className="whitespace-nowrap">
                  {onMap(venue) ? (
                    <span className="inline-flex items-center gap-1 text-ok"><MapPin className="h-3.5 w-3.5" aria-hidden /> On the map</span>
                  ) : (
                    <span className="text-warn">Not found</span>
                  )}
                </td>
                <td>
                  <span className={`badge ${venue.isActive ? "badge-ok" : "badge-warn"}`}>{venue.isActive ? "Open" : "Closed"}</span>
                </td>
                <td className="text-right">
                  <button type="button" onClick={() => open(venue)} className="btn btn-secondary btn-sm">Change and policies</button>
                </td>
              </tr>
            ))}
            {!loaded.loading && !loaded.error && shown.length === 0 && (
              <tr>
                <td colSpan={6} className="py-10 text-center text-ink-2">
                  {venues.length === 0 ? "No venues yet. Add the first one." : "No venues match the search."}
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </>
  );
}
