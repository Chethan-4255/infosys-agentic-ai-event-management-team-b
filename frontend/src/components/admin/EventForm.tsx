"use client";

import { useState } from "react";
import { Plus, Trash2 } from "lucide-react";
import Photo from "../ui/Photo";
import { createEvent, updateEvent } from "../../services/eventService";
import { PreparedImage, fileSizeLabel, prepareImage, uploadEventImage } from "../../services/imageService";
import { categoryLabel } from "../../lib/format";
import { EventItem, TicketTypeInput, TicketTypeItem, VenueItem } from "../../types";

const CATEGORIES = ["hackathon", "ai-ml", "ideathon", "competition", "workshop", "conference"];
/** Select value for a type the host writes in themselves. */
const OTHER = "__other";
const MAX_TICKET_TYPES = 10;

/** One ticket type as the form edits it: numbers stay text until the form is sent. */
interface TicketRow {
  key: string;
  id?: string;
  name: string;
  price: string;
  seats: string;
  description: string;
  /** People holding this ticket already. They keep it, so it cannot be removed. */
  registered: number;
}

let nextRowKey = 0;
const newRowKey = () => `ticket-${++nextRowKey}`;

function ticketRows(tickets: TicketTypeItem[] = []): TicketRow[] {
  return tickets.map((ticket) => ({
    key: newRowKey(),
    id: ticket.id,
    name: ticket.name,
    price: String(ticket.price),
    seats: ticket.seats ? String(ticket.seats) : "",
    description: ticket.description,
    registered: ticket.registered,
  }));
}

const emptyRow = (): TicketRow => ({ key: newRowKey(), name: "", price: "0", seats: "", description: "", registered: 0 });

const two = (n: number) => String(n).padStart(2, "0");
/** The parts of an ISO timestamp that the date and time inputs need, in the host's time zone. */
function inputParts(iso: string) {
  const d = new Date(iso);
  return {
    date: `${d.getFullYear()}-${two(d.getMonth() + 1)}-${two(d.getDate())}`,
    time: `${two(d.getHours())}:${two(d.getMinutes())}`,
  };
}

function startingValues(event?: EventItem) {
  if (!event) {
    return {
      title: "",
      description: "",
      category: "hackathon",
      customCategory: "",
      organizer: "",
      startDate: "",
      start: "10:00",
      endDate: "",
      end: "17:00",
      venueId: "",
      seats: "100",
    };
  }
  const start = inputParts(event.startTime);
  const end = inputParts(event.endTime);
  const known = CATEGORIES.includes(event.category);
  return {
    title: event.title,
    description: event.description,
    category: known ? event.category : OTHER,
    customCategory: known ? "" : event.category,
    organizer: event.organizer,
    startDate: start.date,
    start: start.time,
    endDate: end.date,
    end: end.time,
    venueId: event.venueId,
    seats: String(event.totalSeats),
  };
}

type Values = ReturnType<typeof startingValues>;

/**
 * Every field of an event, for creating one or changing it. Hosts see it on the events
 * page (new event) and on an event's own page in the console (change it).
 */
export default function EventForm({
  event,
  venues,
  onSaved,
  onDiscard,
}: {
  event?: EventItem;
  venues: VenueItem[];
  onSaved: (saved: EventItem) => void;
  onDiscard?: () => void;
}) {
  const [values, setValues] = useState<Values>(() => startingValues(event));
  const [tickets, setTickets] = useState<TicketRow[]>(() => ticketRows(event?.ticketTypes));
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [image, setImage] = useState<PreparedImage | null>(null);
  const [imageBusy, setImageBusy] = useState(false);
  const [saving, setSaving] = useState(false);
  const [saved, setSaved] = useState(false);

  const venue = venues.find((v) => v.id === values.venueId);
  const set = (field: keyof Values) => (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => {
    setSaved(false);
    const value = e.target.value;
    setValues((previous) => ({
      ...previous,
      [field]: value,
      // A one-day event ends on the day it starts, so the end date follows the start date.
      ...(field === "startDate" && (!previous.endDate || previous.endDate === previous.startDate) ? { endDate: value } : {}),
    }));
  };

  const changeTicket = (key: string, field: "name" | "price" | "seats" | "description", value: string) => {
    setSaved(false);
    setTickets((rows) => rows.map((row) => (row.key === key ? { ...row, [field]: value } : row)));
  };
  const addTicket = () => {
    setSaved(false);
    setTickets((rows) => [...rows, emptyRow()]);
  };
  const removeTicket = (key: string) => {
    setSaved(false);
    setTickets((rows) => rows.filter((row) => row.key !== key));
  };

  /** The ticket types to send, and an error for each row that needs fixing. */
  const checkTickets = (seats: number) => {
    const rowErrors: Record<string, string> = {};
    const names = new Set<string>();
    const input: TicketTypeInput[] = [];
    for (const row of tickets) {
      const name = row.name.trim().replace(/\s+/g, " ");
      const price = Number(row.price || "0");
      const rowSeats = row.seats.trim() ? Number(row.seats) : undefined;
      if (!name) rowErrors[row.key] = "Give this ticket a name, such as VIP.";
      else if (names.has(name.toLowerCase())) rowErrors[row.key] = "Two tickets have this name.";
      else if (!Number.isInteger(price) || price < 0) rowErrors[row.key] = "Enter the price in whole rupees, 0 for free.";
      else if (rowSeats !== undefined && (!Number.isInteger(rowSeats) || rowSeats < 1)) rowErrors[row.key] = "Seats must be a whole number, 1 or more, or left empty.";
      else if (rowSeats !== undefined && Number.isInteger(seats) && rowSeats > seats) rowErrors[row.key] = `The event has only ${seats.toLocaleString("en-IN")} seats.`;
      else if (rowSeats !== undefined && rowSeats < row.registered) rowErrors[row.key] = `${row.registered} people already hold this ticket.`;
      names.add(name.toLowerCase());
      input.push({ id: row.id, name, price, seats: rowSeats, description: row.description.trim() });
    }
    return { rowErrors, input };
  };

  const handlePicture = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const input = e.target;
    const file = input.files?.[0];
    setSaved(false);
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

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    const seats = Number(values.seats);
    const start = new Date(`${values.startDate}T${values.start}`);
    const end = new Date(`${values.endDate || values.startDate}T${values.end}`);
    const found: Record<string, string> = {};
    if (!values.title.trim()) found.title = "Give the event a title.";
    const category = values.category === OTHER ? values.customCategory.trim() : values.category;
    if (!category) found.category = "Write the type of event, such as Meetup.";
    if (!values.startDate) found.date = "Pick the day the event starts.";
    if (!values.start || !values.end) found.time = "Enter when the event starts and ends.";
    else if (values.startDate && end <= start) found.time = "The end must be after the start.";
    if (!values.venueId) found.venue = "Choose a venue.";
    if (!Number.isInteger(seats) || seats < 1) found.seats = "Enter a whole number of seats, 1 or more.";
    else if (venue && seats > venue.capacity) found.seats = `This venue holds ${venue.capacity.toLocaleString("en-IN")} people at most.`;
    const ticketCheck = checkTickets(seats);
    Object.assign(found, ticketCheck.rowErrors);
    setErrors(found);
    if (Object.keys(found).length > 0) return;

    setSaving(true);
    try {
      let imageUrl = event?.imageUrl;
      if (image) {
        try {
          imageUrl = await uploadEventImage(image);
        } catch (error) {
          setErrors({ image: error instanceof Error ? error.message : "The picture could not be uploaded. Try again." });
          return;
        }
      }
      const input = {
        title: values.title.trim(),
        description: values.description.trim(),
        category,
        organizer: values.organizer.trim() || undefined,
        venueId: values.venueId,
        startTime: start.toISOString(),
        endTime: end.toISOString(),
        capacity: seats,
        imageUrl,
        ticketTypes: ticketCheck.input,
      };
      const result = event ? await updateEvent(event.id, input) : await createEvent(input);
      setImage(null);
      // New ticket types now have ids, so saving again changes them instead of adding them twice.
      setTickets(ticketRows(result.ticketTypes));
      setSaved(true);
      onSaved(result);
    } catch (error) {
      // For example the venue is already taken at that time, or the date is in the past.
      setErrors({ form: error instanceof Error ? error.message : "The event could not be saved. Please try again." });
    } finally {
      setSaving(false);
    }
  };

  const picture = image?.previewUrl ?? event?.imageUrl;

  return (
    <form onSubmit={handleSubmit} noValidate className="card p-6">
      <h2 className="text-xl font-medium">{event ? "Event details" : "New event"}</h2>
      <div className="mt-5 grid gap-x-5 sm:grid-cols-2">
        <div className="sm:col-span-2">
          <label htmlFor="ev-title" className="label">Title</label>
          <input id="ev-title" value={values.title} onChange={set("title")} aria-invalid={Boolean(errors.title)} className="field" />
          <p className="field-error">{errors.title}</p>
        </div>
        <div>
          <label htmlFor="ev-category" className="label">Type</label>
          <select id="ev-category" value={values.category} onChange={set("category")} className="field">
            {CATEGORIES.map((c) => <option key={c} value={c}>{categoryLabel(c)}</option>)}
            <option value={OTHER}>Other…</option>
          </select>
          {values.category === OTHER && (
            <input
              id="ev-custom-category"
              value={values.customCategory}
              onChange={set("customCategory")}
              maxLength={50}
              placeholder="Write the type, such as Meetup"
              aria-label="Type of event"
              aria-invalid={Boolean(errors.category)}
              className="field mt-2"
            />
          )}
          <p className="field-error">{errors.category}</p>
        </div>
        <div>
          <label htmlFor="ev-organizer" className="label">Organised by</label>
          <input id="ev-organizer" value={values.organizer} onChange={set("organizer")} placeholder="Event Team" className="field" />
          <p className="field-error" />
        </div>
        <div>
          <label htmlFor="ev-start-date" className="label">Starts on</label>
          <input id="ev-start-date" type="date" value={values.startDate} onChange={set("startDate")} aria-invalid={Boolean(errors.date)} className="field" />
          <p className="field-error">{errors.date}</p>
        </div>
        <div>
          <label htmlFor="ev-start" className="label">Starts at</label>
          <input id="ev-start" type="time" value={values.start} onChange={set("start")} aria-invalid={Boolean(errors.time)} className="field" />
          <p className="field-error">{errors.time}</p>
        </div>
        <div>
          <label htmlFor="ev-end-date" className="label">Ends on</label>
          <input id="ev-end-date" type="date" value={values.endDate} onChange={set("endDate")} aria-invalid={Boolean(errors.time)} className="field" />
          <p className="field-error" />
        </div>
        <div>
          <label htmlFor="ev-end" className="label">Ends at</label>
          <input id="ev-end" type="time" value={values.end} onChange={set("end")} aria-invalid={Boolean(errors.time)} className="field" />
          <p className="field-error" />
        </div>
        <div>
          <label htmlFor="ev-venue" className="label">Venue</label>
          <select id="ev-venue" value={values.venueId} onChange={set("venueId")} aria-invalid={Boolean(errors.venue)} className="field">
            <option value="">Choose a venue</option>
            {venues
              .filter((v) => v.isActive || v.id === values.venueId)
              .map((v) => (
                <option key={v.id} value={v.id}>{v.name}, {v.city} (holds {v.capacity.toLocaleString("en-IN")})</option>
              ))}
          </select>
          <p className="field-error">{errors.venue}</p>
        </div>
        <div>
          <label htmlFor="ev-seats" className="label">Seats</label>
          <input id="ev-seats" type="number" min={1} inputMode="numeric" value={values.seats} onChange={set("seats")} aria-invalid={Boolean(errors.seats)} className="field" />
          <p className="field-error">{errors.seats}</p>
        </div>
        <div className="sm:col-span-2">
          <label htmlFor="ev-description" className="label">Description</label>
          <textarea id="ev-description" rows={4} value={values.description} onChange={set("description")} className="field" />
          <p className="field-error" />
        </div>
        <div className="sm:col-span-2">
          <label htmlFor="ev-image" className="label">{event?.imageUrl ? "Replace the picture (optional)" : "Picture (optional)"}</label>
          <div className="flex flex-col gap-4 sm:flex-row sm:items-center">
            {picture && (
              <div className="relative aspect-[16/10] w-full shrink-0 overflow-hidden rounded-control bg-paper sm:w-44">
                <Photo src={picture} alt="The picture for this event" sizes="176px" />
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

      <fieldset className="mt-2 border-t border-line pt-5">
        <legend className="text-lg font-medium">Tickets</legend>
        <p className="hint mt-1">
          {tickets.length === 0
            ? "No ticket types, so the event is free. Add some to offer tickets such as Standard and VIP, each with its own price."
            : "Attendees pick one of these when they register. Leave Seats empty to let a ticket share the event's seats."}
        </p>
        <ul className="mt-3 space-y-3">
          {tickets.map((row, index) => (
            <li key={row.key} className="@container rounded-panel border border-line p-4">
              {/* Sized by the card, not the window: the form is narrow next to the side column. */}
              <div className="grid grid-cols-[minmax(0,1fr)_minmax(0,1fr)_auto] gap-x-3 gap-y-3 @lg:grid-cols-[minmax(0,2fr)_minmax(0,1fr)_minmax(0,1fr)_auto]">
                <div className="col-span-3 @lg:col-span-1">
                  <label htmlFor={`${row.key}-name`} className="label">Ticket name</label>
                  <input
                    id={`${row.key}-name`}
                    value={row.name}
                    onChange={(e) => changeTicket(row.key, "name", e.target.value)}
                    maxLength={60}
                    placeholder={index === 0 ? "Standard" : "VIP"}
                    aria-invalid={Boolean(errors[row.key])}
                    className="field"
                  />
                </div>
                <div>
                  <label htmlFor={`${row.key}-price`} className="label">Price (₹)</label>
                  <input
                    id={`${row.key}-price`}
                    type="number"
                    min={0}
                    step={1}
                    inputMode="numeric"
                    value={row.price}
                    onChange={(e) => changeTicket(row.key, "price", e.target.value)}
                    className="field num"
                  />
                </div>
                <div>
                  <label htmlFor={`${row.key}-seats`} className="label">Seats</label>
                  <input
                    id={`${row.key}-seats`}
                    type="number"
                    min={1}
                    inputMode="numeric"
                    value={row.seats}
                    onChange={(e) => changeTicket(row.key, "seats", e.target.value)}
                    placeholder="Any"
                    className="field num"
                  />
                </div>
                <div className="flex items-end">
                  <button
                    type="button"
                    onClick={() => removeTicket(row.key)}
                    disabled={row.registered > 0}
                    title={row.registered > 0 ? "People hold this ticket, so it cannot be removed" : undefined}
                    aria-label={`Remove the ${row.name.trim() || `ticket ${index + 1}`} ticket`}
                    className="btn btn-secondary h-11"
                  >
                    <Trash2 className="h-4 w-4" aria-hidden />
                  </button>
                </div>
                <div className="col-span-3 @lg:col-span-4">
                  <label htmlFor={`${row.key}-description`} className="label">What it includes (optional)</label>
                  <input
                    id={`${row.key}-description`}
                    value={row.description}
                    onChange={(e) => changeTicket(row.key, "description", e.target.value)}
                    maxLength={300}
                    placeholder="For example a front-row seat and lunch"
                    className="field"
                  />
                </div>
              </div>
              {(errors[row.key] || row.registered > 0) && (
                <p className={errors[row.key] ? "field-error" : "hint num mt-2"}>
                  {errors[row.key] || `${row.registered.toLocaleString("en-IN")} registered with this ticket`}
                </p>
              )}
            </li>
          ))}
        </ul>
        {tickets.length < MAX_TICKET_TYPES && (
          <button type="button" onClick={addTicket} className="btn btn-secondary btn-sm mt-3">
            <Plus className="h-4 w-4" aria-hidden /> Add ticket type
          </button>
        )}
      </fieldset>

      <p className="field-error" role="alert">{errors.form}</p>
      <div className="mt-2 flex flex-wrap items-center gap-2">
        <button type="submit" disabled={imageBusy || saving} className="btn btn-primary">
          {saving ? "Saving…" : event ? "Save changes" : "Create event"}
        </button>
        {onDiscard && (
          <button type="button" onClick={onDiscard} disabled={saving} className="btn btn-secondary">Discard</button>
        )}
        {saved && event && <span className="text-[15px] text-ok" role="status">Saved</span>}
      </div>
    </form>
  );
}
