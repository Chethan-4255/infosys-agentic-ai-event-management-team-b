import { AgentRun, ChatMessage, ChatSummary, EventItem, ToolStep } from "../types";
import { apiFetch } from "./apiClient";
import { ApiEvent, toEvent } from "./eventService";

interface ApiToolCall {
  id: string;
  name: string;
  arguments: Record<string, unknown> | null;
  success: boolean;
  error: string | null;
  result: unknown;
  duration_ms: number | null;
}

interface ApiChatResponse {
  session_id: string;
  response: {
    answer: string;
    intent: string;
    actions_taken: string[];
    sources: string[];
    follow_up_questions: string[];
    tool_calls?: ApiToolCall[];
    events?: ApiEvent[];
  };
}

export interface AssistantReply {
  sessionId: string;
  answer: string;
  intent: string;
  steps: ToolStep[];
  sources: string[];
  followUps: string[];
  events: EventItem[];
}

function toSteps(calls: ApiToolCall[] | undefined): ToolStep[] {
  return (calls ?? []).map((call) => ({
    id: call.id,
    name: call.name,
    arguments: call.arguments ?? {},
    success: call.success,
    error: call.error,
    result: call.result,
    durationMs: call.duration_ms,
  }));
}

function toEvents(events: ApiEvent[] | undefined): EventItem[] {
  return (events ?? []).map(toEvent);
}

/** Tools that change events, venues or registrations. After one runs, lists on the page load again. */
const CHANGING_TOOLS = new Set([
  "create_event",
  "update_event",
  "cancel_event",
  "create_venue",
  "update_venue",
  "register_participant",
  "cancel_registration",
]);

export function changedData(steps: ToolStep[]): boolean {
  return steps.some((step) => step.success && CHANGING_TOOLS.has(step.name));
}

/**
 * Send one message to the assistant. It works out which tools to run (search events,
 * check a venue, register, create an event...) and answers with what it did.
 * Works without a log in for questions; anything that changes data needs an account.
 */
export async function askAssistant(message: string, sessionId: string | null): Promise<AssistantReply> {
  const data = await apiFetch<ApiChatResponse>("/chat", {
    method: "POST",
    body: JSON.stringify({ message, ...(sessionId ? { session_id: sessionId } : {}) }),
  });
  const { response } = data;
  return {
    sessionId: data.session_id,
    answer: response.answer,
    intent: response.intent,
    steps: toSteps(response.tool_calls),
    sources: response.sources ?? [],
    followUps: response.follow_up_questions ?? [],
    events: toEvents(response.events),
  };
}

interface ApiChatSummary {
  session_id: string;
  title: string;
  message_count: number;
  last_active_at: string;
}

interface ApiChatTurn {
  run_id: string;
  message: string;
  answer: string;
  failed: boolean;
  tool_calls: ApiToolCall[];
  sources: string[];
  follow_up_questions: string[];
  events: ApiEvent[];
}

/** The logged-in visitor's saved conversations, most recently used first. */
export async function getMyChats(): Promise<ChatSummary[]> {
  const chats = await apiFetch<ApiChatSummary[]>("/chat/sessions?limit=50");
  return chats.map((chat) => ({
    sessionId: chat.session_id,
    title: chat.title,
    messageCount: chat.message_count,
    lastActiveAt: chat.last_active_at,
  }));
}

/** One saved conversation as chat messages, oldest first. */
export async function getChat(sessionId: string): Promise<ChatMessage[]> {
  const chat = await apiFetch<{ turns: ApiChatTurn[] }>(`/chat/sessions/${encodeURIComponent(sessionId)}`);
  return chat.turns.flatMap((turn): ChatMessage[] => [
    { id: `${turn.run_id}-q`, sender: "user", content: turn.message },
    {
      id: `${turn.run_id}-a`,
      sender: "assistant",
      content: turn.answer,
      steps: toSteps(turn.tool_calls),
      sources: turn.sources,
      followUps: turn.follow_up_questions,
      events: toEvents(turn.events),
      failed: turn.failed,
    },
  ]);
}

interface ApiAgentRun {
  run_id: string;
  user_name: string | null;
  user_email: string | null;
  user_request: string;
  intent: string | null;
  final_response: string | null;
  status: string;
  error: string | null;
  latency_ms: number | null;
  created_at: string;
  tool_calls: { tool_name: string; tool_input: Record<string, unknown> | null; success: boolean; error: string | null; latency_ms: number | null }[];
}

/** The most recent turns of the assistant, newest first. Hosts only. */
export async function getAgentRuns(): Promise<AgentRun[]> {
  const runs = await apiFetch<ApiAgentRun[]>("/agent/runs?limit=100");
  return runs.map((run) => ({
    id: run.run_id,
    userName: run.user_name ?? "Guest",
    userEmail: run.user_email ?? "",
    request: run.user_request,
    intent: run.intent ?? "",
    response: run.final_response ?? "",
    succeeded: run.status === "success",
    error: run.error,
    latencyMs: run.latency_ms,
    createdAt: run.created_at,
    tools: run.tool_calls.map((call) => ({
      name: call.tool_name,
      input: call.tool_input ?? {},
      success: call.success,
      error: call.error,
      latencyMs: call.latency_ms,
    })),
  }));
}
