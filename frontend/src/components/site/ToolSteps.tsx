import { Check, ChevronRight, X } from "lucide-react";
import { ToolStep } from "../../types";

/** "category: hackathon, location: Bengaluru" from a tool's arguments. */
function argumentSummary(args: Record<string, unknown>): string {
  return Object.entries(args)
    .filter(([, value]) => value !== null && value !== undefined && value !== "")
    .map(([key, value]) => `${key}: ${typeof value === "object" ? JSON.stringify(value) : String(value)}`)
    .join(", ");
}

function pretty(value: unknown): string {
  const text = JSON.stringify(value, null, 2) ?? "";
  // A search can return a long list; the start of it is enough to see what came back.
  return text.length > 1800 ? `${text.slice(0, 1800)}\n… (shortened)` : text;
}

/**
 * The tools the assistant ran for one reply, in order. Each row shows the tool name and
 * what it was called with; opening a row shows the full arguments and what came back.
 */
export default function ToolSteps({ steps }: { steps: ToolStep[] }) {
  if (steps.length === 0) return null;

  return (
    <div className="mb-2.5">
      <ol className="overflow-hidden rounded-control border border-line bg-surface">
        {steps.map((step) => {
          const summary = argumentSummary(step.arguments);
          return (
            <li key={step.id} className="border-b border-line last:border-b-0">
              <details className="group">
                <summary className="flex cursor-pointer list-none items-start gap-2 px-2.5 py-2 text-[13px] [&::-webkit-details-marker]:hidden">
                  <span
                    className={`mt-0.5 flex h-4 w-4 shrink-0 items-center justify-center rounded-full ${
                      step.success ? "bg-ok-soft text-ok" : "bg-danger-soft text-danger"
                    }`}
                  >
                    {step.success ? <Check className="h-3 w-3" aria-hidden /> : <X className="h-3 w-3" aria-hidden />}
                    <span className="sr-only">{step.success ? "Done" : "Failed"}</span>
                  </span>
                  <span className="min-w-0 flex-1">
                    <code className="font-mono font-semibold text-ink">{step.name}</code>
                    {summary && <span className="ml-1.5 break-words text-ink-3">{summary}</span>}
                    {!step.success && step.error && <span className="mt-0.5 block text-danger">{step.error}</span>}
                  </span>
                  <ChevronRight className="mt-0.5 h-4 w-4 shrink-0 text-ink-3 transition-transform duration-150 group-open:rotate-90" aria-hidden />
                </summary>
                <div className="space-y-2 border-t border-line bg-paper px-2.5 py-2 text-[12px]">
                  <div>
                    <p className="font-semibold text-ink-3">Called with</p>
                    <pre className="mt-1 overflow-x-auto whitespace-pre-wrap break-words font-mono text-ink-2">{pretty(step.arguments)}</pre>
                  </div>
                  {(step.result !== null || !step.success) && (
                    <div>
                      <p className="font-semibold text-ink-3">Returned</p>
                      <pre className="mt-1 max-h-48 overflow-auto whitespace-pre-wrap break-words font-mono text-ink-2">
                        {pretty(step.success ? step.result : { error: step.error })}
                      </pre>
                    </div>
                  )}
                  {step.durationMs !== null && <p className="num text-ink-3">Took {Math.round(step.durationMs)} ms</p>}
                </div>
              </details>
            </li>
          );
        })}
      </ol>
    </div>
  );
}
