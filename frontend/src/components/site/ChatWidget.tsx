"use client";

import { useEffect, useRef, useState } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { ArrowLeft, ArrowUp, MessageCircle, MessagesSquare, SquarePen, X } from "lucide-react";
import { useAuth } from "../../context/AuthContext";
import { useChat } from "../../context/ChatContext";
import { getMyChats } from "../../services/aiService";
import { getMyRegistrations } from "../../services/registrationService";
import { useLoad } from "../../lib/useLoad";
import { shortDate } from "../../lib/format";
import { ChatSummary, EventItem } from "../../types";
import ChatEventCard from "./ChatEventCard";
import ReplyText from "./ReplyText";
import ToolSteps from "./ToolSteps";

const FOR_ATTENDEES = [
  "Find a hackathon in Bengaluru this month and register me",
  "What have I registered for?",
  "What is the cancellation policy?",
];

const FOR_HOSTS = [
  "Which venues in Hyderabad are free next Saturday for 300 people?",
  "Create a GenAI workshop at T-Hub Innovation Hall next Saturday, 10 am to 4 pm, for 120 people",
  "How many people have registered for each upcoming event?",
];

type PastChats = { state: "loading" } | { state: "failed"; message: string } | { state: "ready"; chats: ChatSummary[] };

/**
 * The assistant, available on every page as a button in the bottom-right corner.
 * It does things by running tools (search events, check a venue, register, create an
 * event) and every reply lists the tools it ran, with a card for each event it talks
 * about. Anyone can ask questions; changing anything needs an account, and creating or
 * changing events needs a host account. Logged-in visitors can reopen their past chats.
 */
export default function ChatWidget() {
  const pathname = usePathname();
  const { user } = useAuth();
  const { open, setOpen, messages, waiting, send, clear, sessionId, openChat } = useChat();
  const [draft, setDraft] = useState("");
  const [showingChats, setShowingChats] = useState(false);
  const [pastChats, setPastChats] = useState<PastChats>({ state: "loading" });
  const [openingChat, setOpeningChat] = useState<string | null>(null);
  const inputRef = useRef<HTMLTextAreaElement>(null);
  const listRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!open) return;
    inputRef.current?.focus();
    const onKey = (event: KeyboardEvent) => {
      if (event.key === "Escape") setOpen(false);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open, setOpen]);

  useEffect(() => {
    listRef.current?.scrollTo({ top: listRef.current.scrollHeight });
  }, [messages, waiting, open, showingChats]);

  const loadPastChats = () => {
    setPastChats({ state: "loading" });
    getMyChats()
      .then((chats) => setPastChats({ state: "ready", chats }))
      .catch((error: unknown) =>
        setPastChats({ state: "failed", message: error instanceof Error ? error.message : "Could not load your chats." })
      );
  };

  const showPastChats = () => {
    setShowingChats(true);
    loadPastChats();
  };

  const pickChat = (chat: ChatSummary) => {
    setOpeningChat(chat.sessionId);
    openChat(chat.sessionId)
      .then(() => setShowingChats(false))
      .catch((error: unknown) =>
        setPastChats({ state: "failed", message: error instanceof Error ? error.message : "Could not open that chat." })
      )
      .finally(() => setOpeningChat(null));
  };

  const startNewChat = () => {
    clear();
    setShowingChats(false);
    inputRef.current?.focus();
  };

  const submit = (text: string) => {
    if (!text.trim() || waiting) return;
    setDraft("");
    setShowingChats(false);
    send(text);
  };

  const register = (event: EventItem) => submit(`Register me for ${event.title} (event ${event.id})`);
  const canRegister = user !== null && user.role !== "ADMIN";
  // The attendee's registrations, loaded when the panel opens and again after any change.
  const myRegistrations = useLoad(open && canRegister ? `chat-registrations-${user.id}` : "chat-registrations-none", () =>
    open && canRegister ? getMyRegistrations() : Promise.resolve([])
  );
  const suggestions = user?.role === "ADMIN" ? FOR_HOSTS : FOR_ATTENDEES;
  const lastReply = [...messages].reverse().find((message) => message.sender === "assistant");
  // Events the visitor is registered for, so their cards say so instead of offering it.
  const registered = new Set<string>(
    (myRegistrations.data ?? []).filter((row) => row.status === "CONFIRMED").map((row) => row.eventId)
  );
  for (const message of messages) {
    for (const step of message.steps ?? []) {
      const eventId = step.arguments.event_id;
      if (!step.success || (typeof eventId !== "number" && typeof eventId !== "string")) continue;
      if (step.name === "register_participant") registered.add(String(eventId));
      if (step.name === "cancel_registration") registered.delete(String(eventId));
    }
  }

  return (
    <>
      <div
        role="dialog"
        aria-label="Event assistant"
        aria-hidden={!open}
        inert={!open}
        data-open={open}
        className="fixed inset-x-0 bottom-0 z-50 flex h-[min(680px,88dvh)] origin-bottom flex-col border border-line bg-surface opacity-0 shadow-[0_12px_32px_rgba(23,25,28,0.16)] transition-[opacity,transform] duration-200 ease-out data-[open=false]:pointer-events-none data-[open=false]:translate-y-4 data-[open=true]:opacity-100 max-sm:rounded-t-card sm:inset-x-auto sm:bottom-24 sm:right-6 sm:h-[min(640px,calc(100dvh-140px))] sm:w-[440px] sm:origin-bottom-right sm:rounded-card sm:data-[open=false]:translate-y-0 sm:data-[open=false]:scale-95"
      >
        <div className="flex items-center justify-between gap-2 border-b border-line py-3 pl-5 pr-3">
          {showingChats ? (
            <div className="flex min-w-0 items-center gap-1">
              <button
                type="button"
                onClick={() => setShowingChats(false)}
                aria-label="Back to the conversation"
                className="-ml-3 flex h-10 w-10 items-center justify-center rounded-control text-ink-2 hover:bg-paper"
              >
                <ArrowLeft className="h-5 w-5" />
              </button>
              <h2 className="text-base">Your chats</h2>
            </div>
          ) : (
            <div className="min-w-0">
              <h2 className="text-base">Event assistant</h2>
              <p className="truncate text-sm text-ink-3">
                {user ? `Acting for ${user.name}${user.role === "ADMIN" ? " (host)" : ""}` : "Not logged in: it can look things up"}
              </p>
            </div>
          )}
          <div className="flex shrink-0">
            {user && !showingChats && (
              <button
                type="button"
                onClick={showPastChats}
                aria-label="Your chats"
                title="Your chats"
                className="flex h-10 w-10 items-center justify-center rounded-control text-ink-2 hover:bg-paper"
              >
                <MessagesSquare className="h-[18px] w-[18px]" />
              </button>
            )}
            {(messages.length > 0 || showingChats) && (
              <button
                type="button"
                onClick={startNewChat}
                disabled={waiting}
                aria-label="New chat"
                title="New chat"
                className="flex h-10 w-10 items-center justify-center rounded-control text-ink-2 hover:bg-paper disabled:text-ink-3"
              >
                <SquarePen className="h-[18px] w-[18px]" />
              </button>
            )}
            <button
              type="button"
              onClick={() => setOpen(false)}
              aria-label="Close assistant"
              className="flex h-10 w-10 items-center justify-center rounded-control text-ink-2 hover:bg-paper"
            >
              <X className="h-5 w-5" />
            </button>
          </div>
        </div>

        {showingChats ? (
          <div className="flex-1 overflow-y-auto px-3 py-3">
            {pastChats.state === "loading" && <p className="px-2 py-3 text-sm text-ink-3">Loading your chats</p>}
            {pastChats.state === "failed" && (
              <div className="px-2 py-3" role="alert">
                <p className="text-sm text-danger">{pastChats.message}</p>
                <button type="button" onClick={loadPastChats} className="btn btn-secondary btn-sm mt-3">
                  Try again
                </button>
              </div>
            )}
            {pastChats.state === "ready" && pastChats.chats.length === 0 && (
              <p className="px-2 py-3 text-sm text-ink-2">No saved chats yet. Your conversations show up here.</p>
            )}
            {pastChats.state === "ready" && pastChats.chats.length > 0 && (
              <ul className="space-y-1">
                {pastChats.chats.map((chat) => (
                  <li key={chat.sessionId}>
                    <button
                      type="button"
                      onClick={() => pickChat(chat)}
                      disabled={openingChat !== null}
                      aria-current={chat.sessionId === sessionId ? "true" : undefined}
                      className="w-full rounded-control px-3 py-2.5 text-left transition-colors duration-150 hover:bg-paper aria-[current=true]:bg-paper disabled:opacity-60"
                    >
                      <span className="line-clamp-2 text-[15px] text-ink">{chat.title}</span>
                      <span className="num mt-0.5 block text-[13px] text-ink-3">
                        {openingChat === chat.sessionId
                          ? "Opening"
                          : `${chat.messageCount} ${chat.messageCount === 1 ? "message" : "messages"}, ${shortDate(chat.lastActiveAt)}`}
                      </span>
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </div>
        ) : (
          <div ref={listRef} className="flex-1 space-y-4 overflow-y-auto px-5 py-4" aria-live="polite">
            {messages.length === 0 && (
              <div>
                <p className="text-[15px] text-ink-2">
                  {user?.role === "ADMIN"
                    ? "Tell it what to do: create or change an event, check a venue, see who registered. It runs the tools and shows each one."
                    : "Tell it what you want: find an event, register, cancel, or ask about a rule. It runs the tools and shows each one."}
                </p>
                <ul className="mt-4 space-y-2">
                  {suggestions.map((suggestion) => (
                    <li key={suggestion}>
                      <button
                        type="button"
                        onClick={() => submit(suggestion)}
                        className="w-full rounded-control border border-line px-3 py-2.5 text-left text-[15px] transition-colors duration-150 hover:border-ink-3"
                      >
                        {suggestion}
                      </button>
                    </li>
                  ))}
                </ul>
              </div>
            )}

            {messages.map((message) =>
              message.sender === "user" ? (
                <div key={message.id} className="flex justify-end">
                  <p className="max-w-[85%] whitespace-pre-wrap rounded-panel bg-ink px-3.5 py-2.5 text-[15px] text-white">
                    {message.content}
                  </p>
                </div>
              ) : (
                <div key={message.id} className="max-w-[94%]">
                  {message.steps && <ToolSteps steps={message.steps} />}
                  <div
                    className={`rounded-panel px-3.5 py-2.5 text-[15px] ${
                      message.failed ? "bg-danger-soft text-danger" : "bg-paper text-ink"
                    }`}
                  >
                    <ReplyText text={message.content} />
                    {message.sources && message.sources.length > 0 && (
                      <p className="mt-2 border-t border-line pt-2 text-[13px] text-ink-3">From: {message.sources.join(", ")}</p>
                    )}
                  </div>
                  {message.events && message.events.length > 0 && (
                    <ul className="mt-2 space-y-2">
                      {message.events.map((event) => (
                        <li key={event.id}>
                          <ChatEventCard
                            event={event}
                            registered={registered.has(event.id)}
                            onRegister={canRegister && !waiting ? register : undefined}
                          />
                        </li>
                      ))}
                    </ul>
                  )}
                  {message === lastReply && !waiting && message.followUps && message.followUps.length > 0 && (
                    <ul className="mt-2.5 flex flex-wrap gap-1.5">
                      {message.followUps.map((followUp) => (
                        <li key={followUp}>
                          <button
                            type="button"
                            onClick={() => submit(followUp)}
                            className="rounded-full border border-line bg-surface px-3 py-1.5 text-left text-[13px] text-ink-2 transition-colors duration-150 hover:border-ink-3 hover:text-ink"
                          >
                            {followUp}
                          </button>
                        </li>
                      ))}
                    </ul>
                  )}
                </div>
              )
            )}

            {waiting && (
              <p className="flex items-center gap-2 text-sm text-ink-3">
                <span className="h-2 w-2 animate-pulse rounded-full bg-accent" aria-hidden />
                Working on it, running the tools it needs
              </p>
            )}
          </div>
        )}

        {!user && (
          <p className="border-t border-line bg-paper px-5 py-2.5 text-sm text-ink-2">
            <Link href={`/login?next=${encodeURIComponent(pathname)}`} className="link">Log in</Link> or{" "}
            <Link href={`/register?next=${encodeURIComponent(pathname)}`} className="link">sign up</Link> to let it register
            you for events and keep your chats.
          </p>
        )}

        <form
          className="flex items-end gap-2 border-t border-line p-3"
          onSubmit={(event) => {
            event.preventDefault();
            submit(draft);
          }}
        >
          <label htmlFor="assistant-question" className="sr-only">
            Message to the assistant
          </label>
          <textarea
            id="assistant-question"
            ref={inputRef}
            rows={1}
            value={draft}
            onChange={(event) => setDraft(event.target.value)}
            onKeyDown={(event) => {
              if (event.key === "Enter" && !event.shiftKey) {
                event.preventDefault();
                submit(draft);
              }
            }}
            placeholder="Ask, or tell it what to do"
            className="field max-h-28 min-h-11 flex-1 resize-none"
          />
          <button type="submit" disabled={!draft.trim() || waiting} aria-label="Send" className="btn btn-primary w-11 shrink-0 px-0">
            <ArrowUp className="h-5 w-5" />
          </button>
        </form>
      </div>

      <button
        type="button"
        onClick={() => setOpen(!open)}
        aria-expanded={open}
        aria-label={open ? "Close assistant" : "Ask the assistant"}
        className="fixed bottom-6 right-6 z-50 flex h-14 items-center gap-2 rounded-full bg-ink px-5 text-[15px] font-semibold text-white shadow-[0_6px_16px_rgba(23,25,28,0.24)] transition-transform duration-150 ease-out active:scale-[0.97] max-sm:data-[open=true]:hidden"
        data-open={open}
      >
        {open ? <X className="h-5 w-5" /> : <MessageCircle className="h-5 w-5" />}
        <span>{open ? "Close" : "Ask the assistant"}</span>
      </button>
    </>
  );
}
