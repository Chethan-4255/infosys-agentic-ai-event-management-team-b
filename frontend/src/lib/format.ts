import { EventItem } from "../types";

const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
const WEEKDAYS = ["Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"];

export interface DateParts {
  day: string;
  month: string;
  year: string;
  weekday: string;
}

/** Split an event date such as "27 Nov 2026" into the parts the pages show. */
export function dateParts(date: string): DateParts {
  const [day = "", month = "", year = ""] = date.trim().split(/\s+/);
  const monthIndex = MONTHS.indexOf(month);
  const parsed = monthIndex >= 0 ? new Date(Number(year), monthIndex, Number(day)) : null;
  const weekday = parsed && !Number.isNaN(parsed.getTime()) ? WEEKDAYS[parsed.getDay()] : "";
  return { day, month, year, weekday };
}

/** "Friday, 27 Nov 2026" */
export function longDate(date: string): string {
  const { weekday } = dateParts(date);
  return weekday ? `${weekday}, ${date}` : date;
}

/** "hackathon" -> "Hackathon", "ai-ml" -> "AI & ML", "design-jam" -> "Design jam". */
export function categoryLabel(category: string): string {
  const name = category.trim().toLowerCase();
  if (name === "ai-ml" || name === "ai & ml" || name === "ai/ml") return "AI & ML";
  const words = name.replace(/[-_]+/g, " ");
  return words.charAt(0).toUpperCase() + words.slice(1);
}

/** "Free" or "₹1,499". */
export function priceLabel(price: number): string {
  return price === 0 ? "Free" : `₹${price.toLocaleString("en-IN")}`;
}

/**
 * What an event costs, for a card: "Free", "₹499", or "From ₹199" when the tickets differ.
 * Empty when the price is not known: chat cards saved in the browser before events had
 * ticket types carry no ticket list.
 */
export function eventPriceLabel(event: EventItem): string {
  if (!Array.isArray(event.ticketTypes)) return "";
  const prices = event.ticketTypes.map((ticket) => ticket.price);
  if (prices.length === 0) return "Free";
  const lowest = Math.min(...prices);
  const highest = Math.max(...prices);
  if (lowest === highest) return priceLabel(lowest);
  return lowest === 0 ? `Free to ${priceLabel(highest)}` : `From ${priceLabel(lowest)}`;
}

/** True while people can still register: the event is upcoming and has a free seat. */
export function isOpen(event: EventItem): boolean {
  return event.status === "UPCOMING" && event.seatsLeft > 0;
}

/** Short text for how many seats are left, and whether it should stand out. */
export function seatsLabel(event: EventItem): { text: string; tone: "muted" | "warn" | "normal" } {
  if (event.status === "CANCELLED") return { text: "Cancelled", tone: "muted" };
  if (event.status === "COMPLETED") return { text: "Ended", tone: "muted" };
  if (event.seatsLeft === 0) return { text: "Full", tone: "muted" };
  const plural = new Intl.PluralRules("en-IN").select(event.seatsLeft) === "one" ? "seat" : "seats";
  const text = `${event.seatsLeft.toLocaleString("en-IN")} ${plural} left`;
  // Under 20% of the seats left is worth pointing out.
  return { text, tone: event.seatsLeft / event.totalSeats < 0.2 ? "warn" : "normal" };
}

/** "6 Dec 2026" from an ISO timestamp. */
export function shortDate(iso: string): string {
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return `${d.getDate()} ${MONTHS[d.getMonth()]} ${d.getFullYear()}`;
}

/** "10:00 am to 4:00 pm" from two ISO timestamps, in the visitor's time zone. */
export function timeRange(startIso: string, endIso: string): string {
  const start = new Date(startIso);
  const end = new Date(endIso);
  if (Number.isNaN(start.getTime()) || Number.isNaN(end.getTime())) return "";
  const clock = (d: Date) => d.toLocaleTimeString("en-IN", { hour: "numeric", minute: "2-digit", hour12: true });
  const sameDay = start.toDateString() === end.toDateString();
  return sameDay ? `${clock(start)} to ${clock(end)}` : `${clock(start)} to ${shortDate(endIso)}, ${clock(end)}`;
}
