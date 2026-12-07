import { EventRule, PolicyDocument } from "../types";
import { apiFetch } from "./apiClient";

interface ApiDocument {
  id: number;
  title: string;
  source: string;
  category: string;
  event_id: number | null;
  venue_id: number | null;
  applies_to: string;
  chunk_count: number;
  word_count: number;
  preview: string;
  updated_at: string;
  text?: string;
}

function toDocument(doc: ApiDocument): PolicyDocument {
  return {
    id: String(doc.id),
    title: doc.title,
    source: doc.source,
    category: doc.category,
    eventId: doc.event_id === null ? undefined : String(doc.event_id),
    venueId: doc.venue_id === null ? undefined : String(doc.venue_id),
    appliesTo: doc.applies_to,
    chunks: doc.chunk_count,
    words: doc.word_count,
    preview: doc.preview,
    updatedAt: doc.updated_at,
    text: doc.text,
  };
}

/** Which policies a list or a new policy is about. Nothing set means the whole site. */
export interface PolicyScope {
  eventId?: string;
  venueId?: string;
}

/**
 * The policy documents the assistant answers from. Hosts only. With an event or a
 * venue, only that one's own policies; with `siteOnly`, only the site-wide ones.
 */
export async function getPolicies(scope: PolicyScope & { siteOnly?: boolean } = {}): Promise<PolicyDocument[]> {
  const query = new URLSearchParams();
  if (scope.eventId) query.set("event_id", scope.eventId);
  if (scope.venueId) query.set("venue_id", scope.venueId);
  if (scope.siteOnly) query.set("scope", "site");
  const suffix = query.toString() ? `?${query}` : "";
  return (await apiFetch<ApiDocument[]>(`/knowledge${suffix}`)).map(toDocument);
}

/** One policy document with its whole text. */
export async function getPolicy(id: string): Promise<PolicyDocument> {
  return toDocument(await apiFetch<ApiDocument>(`/knowledge/${encodeURIComponent(id)}`));
}

/** Add a policy, or replace the one with the same title in the same scope. The assistant can use it straight away. */
export async function savePolicy(title: string, category: string, text: string, scope: PolicyScope = {}): Promise<PolicyDocument> {
  const body = {
    title,
    category,
    text,
    ...(scope.eventId ? { event_id: Number(scope.eventId) } : {}),
    ...(scope.venueId ? { venue_id: Number(scope.venueId) } : {}),
  };
  return toDocument(await apiFetch<ApiDocument>("/knowledge", { method: "POST", body: JSON.stringify(body) }));
}

export async function deletePolicy(id: string): Promise<void> {
  await apiFetch(`/knowledge/${encodeURIComponent(id)}`, { method: "DELETE" });
}

/** The rules of one event, for its public page: the event's own, then its venue's. No login needed. */
export async function getEventRules(eventId: string): Promise<EventRule[]> {
  const rows = await apiFetch<{ id: number; title: string; applies_to: string; text: string }[]>(
    `/events/${encodeURIComponent(eventId)}/policies`
  );
  return rows.map((row) => ({ id: String(row.id), title: row.title, appliesTo: row.applies_to, text: row.text }));
}
