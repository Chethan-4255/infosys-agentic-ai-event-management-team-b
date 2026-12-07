"use client";

import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState, useSyncExternalStore, ReactNode } from "react";
import { ChatMessage } from "../types";
import { askAssistant, changedData, getChat } from "../services/aiService";
import { announceDataChanged } from "../services/apiClient";
import { useAuth } from "./AuthContext";

interface ChatContextType {
  /** Whether the assistant panel is showing. */
  open: boolean;
  setOpen: (open: boolean) => void;
  messages: ChatMessage[];
  /** True while the assistant is working on a reply. */
  waiting: boolean;
  /** Send a message. Opens the panel, so any page can start a conversation. */
  send: (text: string) => void;
  /** Start a new conversation. */
  clear: () => void;
  /** The conversation's id on the server, or null before its first message. */
  sessionId: string | null;
  /** Open a saved conversation of the logged-in visitor. Rejects when it cannot be loaded. */
  openChat: (sessionId: string) => Promise<void>;
}

// The current conversation is kept in the browser, so it survives a page reload.
const STORAGE_KEY = "eventai:chat";
const KEPT_MESSAGES = 60;

interface Conversation {
  /** The account this conversation belongs to ("guest" when logged out). */
  owner: string;
  sessionId: string | null;
  messages: ChatMessage[];
}

const ChatContext = createContext<ChatContextType | undefined>(undefined);

// What was saved before the page loaded, read once and then kept, so every render
// sees the same value. useSyncExternalStore reads it without an effect, and gives
// the server render nothing, since the server has no browser storage.
let savedAtLoad: Conversation | null | undefined;

function readSavedConversation(): Conversation | null {
  if (savedAtLoad === undefined) {
    savedAtLoad = null;
    try {
      const saved = JSON.parse(localStorage.getItem(STORAGE_KEY) ?? "null") as Conversation | null;
      if (saved && typeof saved.owner === "string" && Array.isArray(saved.messages)) savedAtLoad = saved;
    } catch {
      // Nothing usable was saved.
    }
  }
  return savedAtLoad;
}

const noSubscription = () => () => {};

let nextId = 0;
const newId = () => `m${Date.now()}-${nextId++}`;

/**
 * The conversation with the assistant. It lives above the pages, so the box on the home
 * page and the panel in the corner are the same conversation, and it stays while the
 * visitor moves between pages. Logging in or out starts a fresh one.
 */
export function ChatProvider({ children }: { children: ReactNode }) {
  const { user } = useAuth();
  const owner = user?.id ?? "guest";
  const [open, setOpen] = useState(false);
  const [waiting, setWaiting] = useState(false);
  const saved = useSyncExternalStore(noSubscription, readSavedConversation, () => null);
  // Null until the conversation changes during this visit; until then the saved one shows.
  const [changed, setStored] = useState<Conversation | null>(null);
  const stored = changed ?? saved;

  // A conversation that belongs to another account is treated as empty.
  const conversation = useMemo(
    () => (stored && stored.owner === owner ? stored : { owner, sessionId: null, messages: [] }),
    [stored, owner]
  );
  // The newest conversation, for callbacks that finish after a render.
  const latest = useRef(conversation);
  useEffect(() => {
    latest.current = conversation;
  }, [conversation]);
  const busy = useRef(false);

  useEffect(() => {
    if (!changed) return;
    try {
      if (changed.messages.length === 0) localStorage.removeItem(STORAGE_KEY);
      else localStorage.setItem(STORAGE_KEY, JSON.stringify({ ...changed, messages: changed.messages.slice(-KEPT_MESSAGES) }));
    } catch {
      // Storage is full or blocked; the conversation still works for this visit.
    }
  }, [changed]);

  const add = useCallback((forOwner: string, message: ChatMessage, sessionId?: string) => {
    setStored((changedBefore) => {
      const previous = changedBefore ?? readSavedConversation();
      const base = previous && previous.owner === forOwner ? previous : { owner: forOwner, sessionId: null, messages: [] };
      // The visitor logged in or out while the assistant was answering: drop the reply.
      if (latest.current.owner !== forOwner) return changedBefore;
      return { owner: forOwner, sessionId: sessionId ?? base.sessionId, messages: [...base.messages, message] };
    });
  }, []);

  const send = useCallback(
    (text: string) => {
      const question = text.trim();
      if (!question || busy.current) return;
      const { owner: asker, sessionId } = latest.current;

      setOpen(true);
      add(asker, { id: newId(), sender: "user", content: question });
      busy.current = true;
      setWaiting(true);

      askAssistant(question, sessionId)
        .then((reply) => {
          add(
            asker,
            {
              id: newId(),
              sender: "assistant",
              content: reply.answer,
              steps: reply.steps,
              sources: reply.sources,
              followUps: reply.followUps,
              events: reply.events,
            },
            reply.sessionId
          );
          if (changedData(reply.steps)) announceDataChanged();
        })
        .catch((error: unknown) => {
          const reason = error instanceof Error ? error.message : "Something went wrong.";
          add(asker, { id: newId(), sender: "assistant", content: `I could not answer that. ${reason}`, failed: true });
        })
        .finally(() => {
          busy.current = false;
          setWaiting(false);
        });
    },
    [add]
  );

  const clear = useCallback(() => setStored({ owner: latest.current.owner, sessionId: null, messages: [] }), []);

  const openChat = useCallback(async (sessionId: string) => {
    const forOwner = latest.current.owner;
    const messages = await getChat(sessionId);
    if (latest.current.owner === forOwner) setStored({ owner: forOwner, sessionId, messages });
  }, []);

  const value = useMemo<ChatContextType>(
    () => ({
      open,
      setOpen,
      messages: conversation.messages,
      waiting,
      send,
      clear,
      sessionId: conversation.sessionId,
      openChat,
    }),
    [open, conversation.messages, conversation.sessionId, waiting, send, clear, openChat]
  );

  return <ChatContext.Provider value={value}>{children}</ChatContext.Provider>;
}

export function useChat() {
  const context = useContext(ChatContext);
  if (!context) throw new Error("useChat must be used inside ChatProvider");
  return context;
}
