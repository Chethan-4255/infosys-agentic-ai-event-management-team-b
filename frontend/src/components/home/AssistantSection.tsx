"use client";

import { useState } from "react";
import { ArrowUp } from "lucide-react";
import { useChat } from "../../context/ChatContext";
import ToolSteps from "../site/ToolSteps";
import { ToolStep } from "../../types";

const PROMPTS = [
  "Find an AI hackathon in Bengaluru this month and register me",
  "Which venues in Hyderabad can hold 500 people next Saturday?",
  "What have I registered for?",
  "What is the cancellation policy?",
];

// A made-up exchange that shows what a reply looks like. Real replies come from the API.
const EXAMPLE_STEPS: ToolStep[] = [
  {
    id: "example-1",
    name: "search_events",
    arguments: { category: "hackathon", location: "Bengaluru" },
    success: true,
    error: null,
    result: { count: 2 },
    durationMs: 41,
  },
  {
    id: "example-2",
    name: "register_participant",
    arguments: { event_id: 9 },
    success: true,
    error: null,
    result: { registration: { id: 128, status: "confirmed" } },
    durationMs: 63,
  },
];

/**
 * The assistant, introduced near the top of the home page: a box to type into, a few
 * things to try, and an example of a reply. Sending opens the assistant panel with
 * the message already on its way.
 */
export default function AssistantSection() {
  const { send, waiting } = useChat();
  const [draft, setDraft] = useState("");

  const submit = (text: string) => {
    if (!text.trim() || waiting) return;
    setDraft("");
    send(text);
  };

  return (
    <section id="assistant" className="scroll-mt-16 border-b border-line bg-surface">
      <div className="wrap grid gap-10 py-14 lg:grid-cols-12 lg:gap-16 lg:py-20">
        <div className="lg:col-span-7">
          <h2 className="text-3xl sm:text-4xl">Tell the AI assistant what you need</h2>
          <p className="mt-4 max-w-[58ch] text-ink-2">
            It is an agent, not a search box. It works out the steps, runs them with the same tools the site uses (search
            events, check a venue, register, cancel) and shows you each one. Hosts create and change events the same way.
          </p>

          <form
            className="mt-7 flex items-end gap-2 rounded-card border border-line-strong bg-surface p-2 focus-within:border-ink"
            onSubmit={(event) => {
              event.preventDefault();
              submit(draft);
            }}
          >
            <label htmlFor="home-assistant" className="sr-only">
              Message to the assistant
            </label>
            <textarea
              id="home-assistant"
              rows={2}
              value={draft}
              onChange={(event) => setDraft(event.target.value)}
              onKeyDown={(event) => {
                if (event.key === "Enter" && !event.shiftKey) {
                  event.preventDefault();
                  submit(draft);
                }
              }}
              placeholder="What are you looking for?"
              className="min-h-14 flex-1 resize-none bg-transparent px-3 py-2 text-[17px] outline-none placeholder:text-ink-3"
            />
            <button type="submit" disabled={!draft.trim() || waiting} className="btn btn-primary shrink-0">
              Ask <ArrowUp className="h-4 w-4" aria-hidden />
            </button>
          </form>

          <p className="mt-6 text-sm font-semibold text-ink-3">Try one of these</p>
          <ul className="mt-3 flex flex-wrap gap-2">
            {PROMPTS.map((prompt) => (
              <li key={prompt}>
                <button
                  type="button"
                  onClick={() => submit(prompt)}
                  disabled={waiting}
                  className="rounded-full border border-line px-4 py-2 text-left text-[15px] transition-colors duration-150 hover:border-ink-3 disabled:text-ink-3"
                >
                  {prompt}
                </button>
              </li>
            ))}
          </ul>
        </div>

        <div className="lg:col-span-5">
          <div className="rounded-card border border-line bg-paper p-5">
            <p className="text-sm font-semibold text-ink-3">Example of a reply</p>
            <div className="mt-4 flex justify-end">
              <p className="max-w-[88%] rounded-panel bg-ink px-3.5 py-2.5 text-[15px] text-white">
                Find a hackathon in Bengaluru and register me
              </p>
            </div>
            <div className="mt-4">
              <ToolSteps steps={EXAMPLE_STEPS} />
              <p className="rounded-panel bg-surface px-3.5 py-2.5 text-[15px]">
                Done. You are registered for Namma Hack, the 24-hour hackathon in Bengaluru. Your registration number is 128.
              </p>
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}
