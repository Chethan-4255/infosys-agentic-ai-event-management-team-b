"use client";

import { useState } from "react";
import Link from "next/link";
import Photo from "../../../../components/ui/Photo";
import { announceDataChanged } from "../../../../services/apiClient";
import { cancelEvent, createEvent, getAllEvents, getAllVenues, updateEvent } from "../../../../services/eventService";
import { PreparedImage, fileSizeLabel, prepareImage, uploadEventImage } from "../../../../services/imageService";
import { categoryLabel } from "../../../../lib/format";
import { useLoad } from "../../../../lib/useLoad";
import { EventItem } from "../../../../types";

const CATEGORIES = ["hackathon", "ai-ml", "ideathon", "competition", "workshop", "conference"];

const EMPTY_FORM = {
  title: "",
  description: "",
  category: "hackathon",
  date: "",
  start: "10:00",
  end: "17:00",
  venueId: "",
  seats: "100",
};

const two = (n: number) => String(n).padStart(2, "0");
/** The parts of an ISO timestamp that the date and time inputs need, in the host's time zone. */
function inputParts(iso: string) {
  const d = new Date(iso);
  return {
    date: `${d.getFullYear()}-${two(d.getMonth() + 1)}-${two(d.getDate())}`,
    time: `${two(d.getHours())}:${two(d.getMinutes())}`,
  };
}

const STATUS_LABEL: Record<EventItem["status"], string> = { UPCOMING: "Upcoming", COMPLETED: "Ended", CANCELLED: "Cancelled" };

export default function AdminEventsPage() {
  const loaded = useLoad("admin-events", getAllEvents);
  const venues = useLoad("admin-events-venues", getAllVenues);
  const [formOpen, setFormOpen] = useState(false);
  // The event being changed, or null while creating a new one.
  const [editing, setEditing] = useState<EventItem | null>(null);
  const [form, setForm] = useState(EMPTY_FORM);
  const [errors, setErrors] = useState<Record<string, string>>({});
  // The chosen picture, already resized and converted to WebP in the browser.
  const [image, setImage] = useState<PreparedImage | null>(null);
  const [imageBusy, setImageBusy] = useState(false);
  const [saving, setSaving] = useState(false);
  const [cancellingId, setCancellingId] = useState<string | null>(null);
  const [cancelError, setCancelError] = useState("");

  const events = loaded.data ?? [];
  const venue = venues.data?.find((v) => v.id === form.venueId);
  const set = (field: keyof typeof EMPTY_FORM) => (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) =>
    setForm((previous) => ({ ...previous, [field]: e.target.value }));

  const closeForm = () => {
    setForm(EMPTY_FORM);
    setErrors({});
    setImage(null);
    setEditing(null);
    setFormOpen(false);
  };

  const openEdit = (event: EventItem) => {
    const start = inputParts(event.startTime);
    setForm({
      title: event.title,
      description: event.description,
      category: event.category,
      date: start.date,
      start: start.time,
      end: inputParts(event.endTime).time,
      venueId: event.venueId,
      seats: String(event.totalSeats),
    });
    setErrors({});
    setImage(null);
    setEditing(event);
    setFormOpen(true);
    window.scrollTo({ top: 0 });
  };

  const handlePicture = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const input = e.target;
    const file = input.files?.[0];
    if (!file) {
      setImage(null);
      return;
    }
    setImageBusy(true);
    setErrors((previous) => ({ ...previous, image: "" }));
    try {
      setImage(await prepareImage(file));
    } catch (error) {
      setImage(null);
      input.value = "";
      setErrors((previous) => ({ ...previous, image: error instanceof Error ? error.message : "This picture could not be used." }));
    } finally {
      setImageBusy(false);
    }
  };

  const handleSubmit = async (event: React.FormEvent) => {
    event.preventDefault();
    const seats = Number(form.seats);
    const start = new Date(`${form.date}T${form.start}`);
    const end = new Date(`${form.date}T${form.end}`);
    const found: Record<string, string> = {};
    if (!form.title.trim()) found.title = "Give the event a title.";
    if (!form.date) found.date = "Pick the event date.";
    if (!form.start || !form.end) found.time = "Enter when the event starts and ends.";
    else if (form.date && end <= start) found.time = "The end time must be after the start time.";
    if (!form.venueId) found.venue = "Choose a venue.";
    if (!Number.isInteger(seats) || seats < 1) found.seats = "Enter a whole number of seats, 1 or more.";
    else if (venue && seats > venue.capacity) found.seats = `This venue holds ${venue.capacity.toLocaleString("en-IN")} people at most.`;
    setErrors(found);
    if (Object.keys(found).length > 0) return;

    setSaving(true);
    try {
      let imageUrl = editing?.imageUrl;
      if (image) {
        try {
          imageUrl = await uploadEventImage(image);
        } catch (error) {
          setErrors({ image: error instanceof Error ? error.message : "The picture could not be uploaded. Try again." });
          return;
        }
      }
      const input = {
        title: form.title.trim(),
        description: form.description.trim(),
        category: form.category,
        venueId: form.venueId,
        startTime: start.toISOString(),
        endTime: end.toISOString(),
        capacity: seats,
        imageUrl,
      };
      if (editing) await updateEvent(editing.id, input);
      else await createEvent(input);
      closeForm();
      announceDataChanged();
    } catch (error) {
      // For example the venue is already taken at that time, or the date is in the past.
      setErrors({ form: error instanceof Error ? error.message : "The event could not be saved. Please try again." });
    } finally {
      setSaving(false);
    }
  };

  const handleCancelEvent = async (id: string) => {
    setCancelError("");
    try {
      await cancelEvent(id);
      setCancellingId(null);
      announceDataChanged();
    } catch (error) {
      setCancelError(error instanceof Error ? error.message : "The event could not be cancelled. Please try again.");
    }
  };

  return (
    <>
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-3xl">Events</h1>
          <p className="mt-1 max-w-[62ch] text-ink-2">
            Create, change and cancel events here, or tell the assistant in the corner, for example “create a workshop at
            T-Hub next Saturday for 120 people”.
          </p>
        </div>
        {!formOpen && (
          <button type="button" onClick={() => setFormOpen(true)} className="btn btn-primary btn-sm">Create event</button>
        )}
      </div>

      {formOpen && (
        <form onSubmit={handleSubmit} noValidate className="card mt-6 p-6">
          <h2 className="text-xl font-medium">{editing ? "Change event" : "New event"}</h2>
          <div className="mt-5 grid gap-x-5 sm:grid-cols-2">
            <div className="sm:col-span-2">
              <label htmlFor="ev-title" className="label">Title</label>
              <input id="ev-title" value={form.title} onChange={set("title")} aria-invalid={Boolean(errors.title)} className="field" />
              <p className="field-error">{errors.title}</p>
            </div>
            <div>
              <label htmlFor="ev-category" className="label">Type</label>
              <select id="ev-category" value={form.category} onChange={set("category")} className="field">
                {[...new Set([...CATEGORIES, form.category])].map((c) => <option key={c} value={c}>{categoryLabel(c)}</option>)}
              </select>
              <p className="field-error" />
            </div>
            <div>
              <label htmlFor="ev-date" className="label">Date</label>
              <input id="ev-date" type="date" value={form.date} onChange={set("date")} aria-invalid={Boolean(errors.date)} className="field" />
              <p className="field-error">{errors.date}</p>
            </div>
            <div>
              <label htmlFor="ev-start" className="label">Starts at</label>
              <input id="ev-start" type="time" value={form.start} onChange={set("start")} aria-invalid={Boolean(errors.time)} className="field" />
              <p className="field-error">{errors.time}</p>
            </div>
            <div>
              <label htmlFor="ev-end" className="label">Ends at</label>
              <input id="ev-end" type="time" value={form.end} onChange={set("end")} aria-invalid={Boolean(errors.time)} className="field" />
              <p className="field-error" />
            </div>
            <div>
              <label htmlFor="ev-venue" className="label">Venue</label>
              <select id="ev-venue" value={form.venueId} onChange={set("venueId")} aria-invalid={Boolean(errors.venue)} className="field">
                <option value="">Choose a venue</option>
                {(venues.data ?? []).map((v) => (
                  <option key={v.id} value={v.id}>{v.name}, {v.city} (holds {v.capacity.toLocaleString("en-IN")})</option>
                ))}
              </select>
              <p className="field-error">{errors.venue}</p>
            </div>
            <div>
              <label htmlFor="ev-seats" className="label">Seats</label>
              <input id="ev-seats" type="number" min={1} inputMode="numeric" value={form.seats} onChange={set("seats")} aria-invalid={Boolean(errors.seats)} className="field" />
              <p className="field-error">{errors.seats}</p>
            </div>
            <div className="sm:col-span-2">
              <label htmlFor="ev-description" className="label">Description</label>
              <textarea id="ev-description" rows={3} value={form.description} onChange={set("description")} className="field" />
              <p className="field-error" />
            </div>
            <div className="sm:col-span-2">
              <label htmlFor="ev-image" className="label">{editing?.imageUrl ? "Replace the picture (optional)" : "Picture (optional)"}</label>
              <div className="flex flex-col gap-4 sm:flex-row sm:items-center">
                {(image || editing?.imageUrl) && (
                  <div className="relative aspect-[16/10] w-full shrink-0 overflow-hidden rounded-control bg-paper sm:w-44">
                    <Photo src={image?.previewUrl ?? editing?.imageUrl ?? ""} alt="The picture for this event" sizes="176px" />
                  </div>
                )}
                <div className="min-w-0 flex-1">
                  <input
                    id="ev-image"
                    type="file"
                    accept="image/jpeg,image/png,image/webp"
                    onChange={handlePicture}
                    aria-invalid={Boolean(errors.image)}
                    aria-describedby="ev-image-note"
                    className="file-field"
                  />
                  <p id="ev-image-note" className={errors.image ? "field-error" : "hint num"}>
                    {errors.image ||
                      (imageBusy
                        ? "Preparing the picture"
                        : image
                          ? `Ready to upload: ${image.width} × ${image.height}, ${fileSizeLabel(image.blob.size)}${image.blob.type === "image/webp" ? " as WebP" : ""}`
                          : "A wide photo works best. It is resized and converted to WebP before it is uploaded.")}
                  </p>
                </div>
              </div>
            </div>
          </div>
          <p className="field-error" role="alert">{errors.form}</p>
          <div className="mt-2 flex gap-2">
            <button type="submit" disabled={imageBusy || saving} className="btn btn-primary">
              {saving ? "Saving…" : editing ? "Save changes" : "Create event"}
            </button>
            <button type="button" onClick={closeForm} disabled={saving} className="btn btn-secondary">Discard</button>
          </div>
        </form>
      )}

      {loaded.error && (
        <div className="card mt-6 p-6" role="alert">
          <p className="font-medium">Events could not be loaded</p>
          <p className="mt-1 text-ink-2">{loaded.error}</p>
          <button type="button" onClick={loaded.reload} className="btn btn-secondary btn-sm mt-4">Try again</button>
        </div>
      )}

      <div className="card mt-6 overflow-x-auto">
        <table className="tbl">
          <thead>
            <tr>
              <th>Event</th>
              <th>Type</th>
              <th>Date</th>
              <th>Registered</th>
              <th>Status</th>
              <th><span className="sr-only">Actions</span></th>
            </tr>
          </thead>
          <tbody>
            {loaded.loading && (
              <tr><td colSpan={6}><div className="skeleton h-6 w-full" aria-hidden /></td></tr>
            )}
            {events.map((event) => (
              <tr key={event.id}>
                <td>
                  <div className="flex items-center gap-3">
                    <span className="relative h-10 w-14 shrink-0 overflow-hidden rounded-[6px] bg-paper">
                      {event.imageUrl && <Photo src={event.imageUrl} alt="" sizes="56px" />}
                    </span>
                    <span className="min-w-0">
                      <Link href={`/events/${event.id}`} className="font-medium hover:text-accent">{event.title}</Link>
                      <span className="block text-sm text-ink-3">{event.city ? `${event.venue}, ${event.city}` : event.venue}</span>
                    </span>
                  </div>
                </td>
                <td className="whitespace-nowrap">{categoryLabel(event.category)}</td>
                <td className="num whitespace-nowrap">{event.date}</td>
                <td className="num whitespace-nowrap">
                  {(event.totalSeats - event.seatsLeft).toLocaleString("en-IN")} / {event.totalSeats.toLocaleString("en-IN")}
                </td>
                <td>
                  <span className={`badge ${event.status === "UPCOMING" ? "badge-ok" : ""}`}>{STATUS_LABEL[event.status]}</span>
                </td>
                <td className="whitespace-nowrap text-right">
                  {event.status === "UPCOMING" &&
                    (cancellingId === event.id ? (
                      <span className="inline-flex flex-col items-end gap-1">
                        <span className="inline-flex gap-2">
                          <button type="button" onClick={() => handleCancelEvent(event.id)} className="btn btn-secondary btn-sm">
                            Yes, cancel event
                          </button>
                          <button type="button" onClick={() => setCancellingId(null)} className="btn btn-secondary btn-sm">Keep</button>
                        </span>
                        <span className="text-sm text-ink-3">Everyone registered is cancelled too.</span>
                        {cancelError && <span className="text-sm text-danger" role="alert">{cancelError}</span>}
                      </span>
                    ) : (
                      <span className="inline-flex gap-2">
                        <button type="button" onClick={() => openEdit(event)} className="btn btn-secondary btn-sm">Change</button>
                        <button
                          type="button"
                          onClick={() => {
                            setCancelError("");
                            setCancellingId(event.id);
                          }}
                          className="btn btn-secondary btn-sm"
                        >
                          Cancel
                        </button>
                      </span>
                    ))}
                </td>
              </tr>
            ))}
            {!loaded.loading && !loaded.error && events.length === 0 && (
              <tr>
                <td colSpan={6} className="py-10 text-center text-ink-2">No events yet. Create the first one.</td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </>
  );
}
