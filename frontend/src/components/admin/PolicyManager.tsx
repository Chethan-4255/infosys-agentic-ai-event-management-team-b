"use client";

import { useState } from "react";
import { Search } from "lucide-react";
import { deletePolicy, getPolicies, getPolicy, PolicyScope, savePolicy } from "../../services/knowledgeService";
import { getAllEvents, getAllVenues } from "../../services/eventService";
import { shortDate } from "../../lib/format";
import { useLoad } from "../../lib/useLoad";
import { PolicyDocument } from "../../types";

const CATEGORIES: Record<string, string> = {
  registration_policy: "Registration",
  cancellation_policy: "Cancellation",
  venue_policy: "Venue rules",
  event_rules: "Event rules",
  operations: "Catering and AV",
  safety_accessibility: "Safety and accessibility",
  hackathon_rules: "Hackathon rules",
  general: "General",
};
const categoryName = (category: string) => CATEGORIES[category] ?? category.replace(/_/g, " ");

const MAX_FILE_BYTES = 500_000;

type Filter = "ALL" | "SITE" | "VENUE" | "EVENT";

/** "site", "venue:8" or "event:17", the value of the "Applies to" picker. */
const scopeKey = (scope: PolicyScope) => (scope.eventId ? `event:${scope.eventId}` : scope.venueId ? `venue:${scope.venueId}` : "site");
const scopeOf = (key: string): PolicyScope =>
  key.startsWith("event:") ? { eventId: key.slice(6) } : key.startsWith("venue:") ? { venueId: key.slice(6) } : {};

/**
 * Add, read, change and delete policies. Given `scope` (one event or one venue), it
 * manages that one's own policies. Without it, it lists every policy with a filter,
 * and the form asks what a new policy applies to: the whole site, a venue or an event.
 */
export default function PolicyManager({
  scope,
  emptyText = "No policies yet.",
}: {
  scope?: PolicyScope;
  emptyText?: string;
}) {
  const fixed = scope !== undefined;
  const key = fixed ? scopeKey(scope) : "all";
  const loaded = useLoad(`policies-${key}`, () => getPolicies(scope ?? {}));
  const venues = useLoad(fixed ? "policies-no-venues" : "policies-venues", () => (fixed ? Promise.resolve([]) : getAllVenues(true)));
  const events = useLoad(fixed ? "policies-no-events" : "policies-events", () => (fixed ? Promise.resolve([]) : getAllEvents()));

  const emptyForm = { title: "", category: scope?.eventId ? "event_rules" : scope?.venueId ? "venue_policy" : "general", text: "", appliesTo: fixed ? key : "site" };
  const [formOpen, setFormOpen] = useState(false);
  // The policy being changed, so a new name or scope can replace it.
  const [editing, setEditing] = useState<PolicyDocument | null>(null);
  const [values, setValues] = useState(emptyForm);
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [saving, setSaving] = useState(false);
  const [notice, setNotice] = useState("");
  const [search, setSearch] = useState("");
  const [filter, setFilter] = useState<Filter>("ALL");
  const [openId, setOpenId] = useState<string | null>(null);
  const [opened, setOpened] = useState<Record<string, PolicyDocument>>({});
  const [deletingId, setDeletingId] = useState<string | null>(null);
  const [rowError, setRowError] = useState<{ id: string; message: string } | null>(null);

  const documents = loaded.data ?? [];
  const query = search.trim().toLowerCase();
  const shown = documents.filter(
    (doc) =>
      (filter === "ALL" ||
        (filter === "SITE" && !doc.eventId && !doc.venueId) ||
        (filter === "VENUE" && doc.venueId) ||
        (filter === "EVENT" && doc.eventId)) &&
      (query === "" || [doc.title, doc.appliesTo, doc.preview, categoryName(doc.category)].some((text) => text.toLowerCase().includes(query)))
  );

  const closeForm = () => {
    setValues(emptyForm);
    setEditing(null);
    setErrors({});
    setFormOpen(false);
  };

  const readFile = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    if (file.size > MAX_FILE_BYTES) {
      setErrors({ text: "That file is too big. Use a text file under 500 KB." });
      e.target.value = "";
      return;
    }
    const text = await file.text();
    setValues((previous) => ({
      ...previous,
      text,
      title: previous.title || file.name.replace(/\.(md|txt)$/i, "").replace(/[_-]+/g, " "),
    }));
    setErrors({});
  };

  const edit = async (doc: PolicyDocument) => {
    setRowError(null);
    try {
      const full = opened[doc.id] ?? (await getPolicy(doc.id));
      setValues({ title: full.title, category: full.category, text: full.text ?? "", appliesTo: scopeKey(full) });
      setEditing(full);
      setErrors({});
      setFormOpen(true);
    } catch (error) {
      setRowError({ id: doc.id, message: error instanceof Error ? error.message : "Could not open the policy." });
    }
  };

  const toggle = async (doc: PolicyDocument) => {
    if (openId === doc.id) {
      setOpenId(null);
      return;
    }
    setOpenId(doc.id);
    if (!opened[doc.id]) {
      try {
        const full = await getPolicy(doc.id);
        setOpened((previous) => ({ ...previous, [doc.id]: full }));
      } catch (error) {
        setRowError({ id: doc.id, message: error instanceof Error ? error.message : "Could not open the policy." });
      }
    }
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    const found: Record<string, string> = {};
    if (!values.title.trim()) found.title = "Give the policy a name.";
    if (values.text.trim().length < 20) found.text = "Write the rules, or choose a file.";
    setErrors(found);
    if (Object.keys(found).length > 0) return;
    setSaving(true);
    try {
      const saved = await savePolicy(values.title.trim(), values.category, values.text.trim(), scopeOf(values.appliesTo));
      // A new name or scope is stored as a new policy, so the old one goes.
      if (editing && editing.id !== saved.id) await deletePolicy(editing.id);
      setOpened((previous) => ({ ...previous, [saved.id]: saved }));
      setNotice(`"${saved.title}" is saved for ${saved.appliesTo === "Whole site" ? "the whole site" : saved.appliesTo}. The assistant uses it from the next question.`);
      closeForm();
      loaded.reload();
    } catch (error) {
      setErrors({ form: error instanceof Error ? error.message : "The policy could not be saved. Please try again." });
    } finally {
      setSaving(false);
    }
  };

  const handleDelete = async (doc: PolicyDocument) => {
    setRowError(null);
    try {
      await deletePolicy(doc.id);
      setDeletingId(null);
      setNotice(`"${doc.title}" is deleted. The assistant no longer uses it.`);
      loaded.reload();
    } catch (error) {
      setRowError({ id: doc.id, message: error instanceof Error ? error.message : "The policy could not be deleted." });
    }
  };

  const prefix = fixed ? `policy-${key.replace(":", "-")}` : "policy";

  return (
    <div>
      <div className="flex flex-wrap items-center justify-between gap-3">
        {!fixed ? (
          <div className="flex flex-wrap items-end gap-4">
            <div className="w-full max-w-xs">
              <label htmlFor={`${prefix}-search`} className="label">Search</label>
              <div className="relative">
                <Search className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-3" aria-hidden />
                <input id={`${prefix}-search`} type="search" value={search} onChange={(e) => setSearch(e.target.value)} placeholder="Name, venue, event or words" className="field pl-10" />
              </div>
            </div>
            <div>
              <label htmlFor={`${prefix}-filter`} className="label">Applies to</label>
              <select id={`${prefix}-filter`} value={filter} onChange={(e) => setFilter(e.target.value as Filter)} className="field">
                <option value="ALL">Everything</option>
                <option value="SITE">Whole site</option>
                <option value="VENUE">Venues</option>
                <option value="EVENT">Events</option>
              </select>
            </div>
          </div>
        ) : (
          <span />
        )}
        {!formOpen && (
          <button type="button" onClick={() => { setValues(emptyForm); setFormOpen(true); }} className="btn btn-primary btn-sm">
            Add policy
          </button>
        )}
      </div>

      {notice && <p className="mt-4 rounded-control bg-paper px-4 py-2.5 text-[15px]" role="status">{notice}</p>}

      {formOpen && (
        <form onSubmit={handleSubmit} noValidate className="mt-4 rounded-card border border-line p-5">
          <div className="grid gap-x-5 sm:grid-cols-2">
            <div>
              <label htmlFor={`${prefix}-title`} className="label">Name</label>
              <input id={`${prefix}-title`} value={values.title} onChange={(e) => setValues({ ...values, title: e.target.value })} aria-invalid={Boolean(errors.title)} placeholder={scope?.venueId ? "Parking and entry" : scope?.eventId ? "Team rules" : "Registration rules"} className="field" />
              <p className="field-error">{errors.title}</p>
            </div>
            <div>
              <label htmlFor={`${prefix}-category`} className="label">Topic</label>
              <select id={`${prefix}-category`} value={values.category} onChange={(e) => setValues({ ...values, category: e.target.value })} className="field">
                {Object.entries(CATEGORIES).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
              </select>
              <p className="field-error" />
            </div>
            {!fixed && (
              <div className="sm:col-span-2">
                <label htmlFor={`${prefix}-applies`} className="label">Applies to</label>
                <select id={`${prefix}-applies`} value={values.appliesTo} onChange={(e) => setValues({ ...values, appliesTo: e.target.value })} className="field">
                  <option value="site">The whole site</option>
                  <optgroup label="One venue">
                    {(venues.data ?? []).map((v) => <option key={v.id} value={`venue:${v.id}`}>{v.name}, {v.city}</option>)}
                  </optgroup>
                  <optgroup label="One event">
                    {(events.data ?? []).filter((ev) => ev.status === "UPCOMING").map((ev) => (
                      <option key={ev.id} value={`event:${ev.id}`}>{ev.title} ({ev.date})</option>
                    ))}
                  </optgroup>
                </select>
                <p className="hint">An event also follows its venue&apos;s policies and the site-wide ones.</p>
              </div>
            )}
            <div className="sm:col-span-2">
              <label htmlFor={`${prefix}-file`} className="label">Load from a file (optional)</label>
              <input id={`${prefix}-file`} type="file" accept=".txt,.md,text/plain,text/markdown" onChange={readFile} className="file-field" />
              <p className="hint">A .txt or .md file. Its text goes into the box below, where you can still change it.</p>
            </div>
            <div className="sm:col-span-2">
              <label htmlFor={`${prefix}-text`} className="label">Rules</label>
              <textarea id={`${prefix}-text`} rows={8} value={values.text} onChange={(e) => setValues({ ...values, text: e.target.value })} aria-invalid={Boolean(errors.text)} className="field" />
              <p className={errors.text ? "field-error" : "hint num"}>
                {errors.text || `${values.text.trim() ? values.text.trim().split(/\s+/).length.toLocaleString("en-IN") : 0} words. Write each rule as a full sentence that names what it is about.`}
              </p>
            </div>
          </div>
          <p className="field-error" role="alert">{errors.form}</p>
          <div className="mt-2 flex gap-2">
            <button type="submit" disabled={saving} className="btn btn-primary btn-sm">{saving ? "Saving…" : "Save policy"}</button>
            <button type="button" onClick={closeForm} disabled={saving} className="btn btn-secondary btn-sm">Discard</button>
          </div>
        </form>
      )}

      {loaded.error && (
        <div className="mt-4" role="alert">
          <p className="text-sm text-danger">{loaded.error}</p>
          <button type="button" onClick={loaded.reload} className="btn btn-secondary btn-sm mt-2">Try again</button>
        </div>
      )}

      <ul className="mt-4 space-y-3">
        {loaded.loading && !loaded.data && <li className="skeleton h-20 w-full" aria-hidden />}
        {shown.map((doc) => (
          <li key={doc.id} className="rounded-card border border-line p-4">
            <div className="flex flex-wrap items-start justify-between gap-3">
              <div className="min-w-0">
                <p className="font-medium">{doc.title}</p>
                <p className="num text-sm text-ink-3">
                  {!fixed && <span className="font-medium text-ink-2">{doc.appliesTo} · </span>}
                  {categoryName(doc.category)} · {doc.words.toLocaleString("en-IN")} words · changed {shortDate(doc.updatedAt)}
                </p>
              </div>
              <div className="flex shrink-0 flex-wrap gap-2">
                <button type="button" onClick={() => toggle(doc)} className="btn btn-secondary btn-sm">{openId === doc.id ? "Hide" : "Read"}</button>
                <button type="button" onClick={() => edit(doc)} className="btn btn-secondary btn-sm">Change</button>
                {deletingId === doc.id ? (
                  <>
                    <button type="button" onClick={() => handleDelete(doc)} className="btn btn-sm bg-danger text-white hover:bg-danger/90">Yes, delete</button>
                    <button type="button" onClick={() => setDeletingId(null)} className="btn btn-secondary btn-sm">Keep</button>
                  </>
                ) : (
                  <button type="button" onClick={() => setDeletingId(doc.id)} className="btn btn-secondary btn-sm">Delete</button>
                )}
              </div>
            </div>
            <p className="mt-2 text-[15px] text-ink-2">{openId === doc.id ? opened[doc.id]?.text ?? "Loading…" : doc.preview}</p>
            {rowError?.id === doc.id && <p className="mt-2 text-sm text-danger" role="alert">{rowError.message}</p>}
          </li>
        ))}
        {!loaded.loading && !loaded.error && shown.length === 0 && (
          <li className="rounded-card border border-dashed border-line p-5 text-center text-[15px] text-ink-2">
            {documents.length === 0 ? emptyText : "No policies match."}
          </li>
        )}
      </ul>
    </div>
  );
}
