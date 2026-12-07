"use client";

import { useState } from "react";
import { Search } from "lucide-react";
import ToolSteps from "../../../../components/site/ToolSteps";
import { getAgentRuns } from "../../../../services/aiService";
import { shortDate } from "../../../../lib/format";
import { useLoad } from "../../../../lib/useLoad";
import { AgentRun } from "../../../../types";

const seconds = (ms: number | null) => (ms === null ? "" : `${(ms / 1000).toFixed(1)} s`);

function when(iso: string): string {
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return `${shortDate(iso)}, ${d.toLocaleTimeString("en-IN", { hour: "numeric", minute: "2-digit", hour12: true })}`;
}

/** Every message sent to the assistant, with the tools it ran. Saved by the backend on each turn. */
export default function AgentActivityPage() {
  const { data, loading, error, reload } = useLoad("admin-agent-runs", getAgentRuns);
  const [search, setSearch] = useState("");
  const [result, setResult] = useState<"ALL" | "OK" | "FAILED">("ALL");
  const [selectedId, setSelectedId] = useState<string | null>(null);

  const all = data ?? [];
  // A run counts as failed when the agent itself failed or any tool it ran reported an error.
  const failed = (run: AgentRun) => !run.succeeded || run.tools.some((tool) => !tool.success);
  const query = search.trim().toLowerCase();
  const runs = all.filter(
    (run) =>
      (result === "ALL" || (result === "FAILED") === failed(run)) &&
      (query === "" ||
        [run.request, run.intent, run.userName, run.userEmail, ...run.tools.map((tool) => tool.name)].some((value) =>
          value.toLowerCase().includes(query)
        ))
  );
  const timed = all.filter((run) => run.latencyMs !== null);
  const average = timed.length ? timed.reduce((sum, run) => sum + (run.latencyMs ?? 0), 0) / timed.length : null;
  const selected = all.find((run) => run.id === selectedId) ?? null;

  return (
    <>
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-3xl">Agent activity</h1>
          <p className="num mt-1 text-ink-2">
            {loading
              ? "Loading runs"
              : `${all.length} recent runs, ${all.filter(failed).length} with a failed step${average === null ? "" : `, ${seconds(average)} on average`}`}
          </p>
        </div>
        <button type="button" onClick={reload} className="btn btn-secondary btn-sm">Refresh</button>
      </div>

      <div className="mt-6 grid gap-4 sm:grid-cols-[1.6fr_1fr]">
        <div>
          <label htmlFor="run-search" className="label">Search</label>
          <div className="relative">
            <Search className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-3" aria-hidden />
            <input id="run-search" type="search" value={search} onChange={(e) => setSearch(e.target.value)} placeholder="Message, person, intent or tool" className="field pl-10" />
          </div>
        </div>
        <div>
          <label htmlFor="run-result" className="label">Result</label>
          <select id="run-result" value={result} onChange={(e) => setResult(e.target.value as typeof result)} className="field">
            <option value="ALL">All results</option>
            <option value="OK">Succeeded</option>
            <option value="FAILED">Had a failed step</option>
          </select>
        </div>
      </div>

      {error && (
        <div className="card mt-6 p-6" role="alert">
          <p className="font-medium">Agent activity could not be loaded</p>
          <p className="mt-1 text-ink-2">{error}</p>
          <button type="button" onClick={reload} className="btn btn-secondary btn-sm mt-4">Try again</button>
        </div>
      )}

      <div className="card mt-6 overflow-x-auto">
        <table className="tbl">
          <thead>
            <tr>
              <th>When</th>
              <th>Message</th>
              <th>Tools run</th>
              <th>Took</th>
              <th>Result</th>
              <th><span className="sr-only">Details</span></th>
            </tr>
          </thead>
          <tbody>
            {loading && (
              <tr><td colSpan={6}><div className="skeleton h-6 w-full" aria-hidden /></td></tr>
            )}
            {runs.map((run) => (
              <tr key={run.id} className={selectedId === run.id ? "bg-paper" : undefined}>
                <td className="num whitespace-nowrap">
                  {when(run.createdAt)}
                  <p className="text-sm text-ink-3">{run.userName}</p>
                </td>
                <td className="max-w-[340px]">
                  <span className="line-clamp-2">{run.request}</span>
                  {run.intent && <p className="text-sm text-ink-3">{run.intent.replace(/_/g, " ")}</p>}
                </td>
                <td>
                  {run.tools.length === 0 ? (
                    <span className="text-ink-3">None</span>
                  ) : (
                    <span className="font-mono text-[13px]">{run.tools.map((tool) => tool.name).join(" → ")}</span>
                  )}
                </td>
                <td className="num whitespace-nowrap">{seconds(run.latencyMs)}</td>
                <td>
                  <span className={`badge ${failed(run) ? "badge-danger" : "badge-ok"}`}>{failed(run) ? "Failed step" : "Succeeded"}</span>
                </td>
                <td className="text-right">
                  <button
                    type="button"
                    aria-expanded={selectedId === run.id}
                    onClick={() => setSelectedId(selectedId === run.id ? null : run.id)}
                    className="btn btn-secondary btn-sm whitespace-nowrap"
                  >
                    {selectedId === run.id ? "Hide details" : "View details"}
                  </button>
                </td>
              </tr>
            ))}
            {!loading && !error && runs.length === 0 && (
              <tr>
                <td colSpan={6} className="py-10 text-center text-ink-2">
                  {all.length === 0
                    ? "Nobody has used the assistant yet. Runs show up here as soon as someone sends it a message."
                    : "No runs match. Change the search or the result filter."}
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>

      {selected && (
        <section className="card mt-6 p-6" aria-label="Run details">
          <h2 className="text-xl font-medium">Run details</h2>
          <dl className="mt-4">
            {[
              ["Asked by", selected.userEmail ? `${selected.userName} (${selected.userEmail})` : selected.userName],
              ["Message", selected.request],
              ["Reply", selected.error ?? selected.response],
            ].map(([term, value]) => (
              <div key={term} className="grid gap-1 border-t border-line py-3 sm:grid-cols-[140px_1fr]">
                <dt className="text-ink-3">{term}</dt>
                <dd className="whitespace-pre-wrap">{value}</dd>
              </div>
            ))}
            <div className="grid gap-1 border-t border-line py-3 sm:grid-cols-[140px_1fr]">
              <dt className="text-ink-3">Tools run</dt>
              <dd>
                {selected.tools.length === 0 ? (
                  "None. The assistant answered without running a tool."
                ) : (
                  <ToolSteps
                    steps={selected.tools.map((tool, index) => ({
                      id: `${selected.id}-${index}`,
                      name: tool.name,
                      arguments: tool.input,
                      success: tool.success,
                      error: tool.error,
                      result: null,
                      durationMs: tool.latencyMs,
                    }))}
                  />
                )}
              </dd>
            </div>
          </dl>
        </section>
      )}
    </>
  );
}
