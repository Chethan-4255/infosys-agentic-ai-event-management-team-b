export const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000/api";

const TOKEN_KEY = "token";
const USER_KEY = "user";

/** An error response from the API, with the HTTP status and the message the server gave. */
export class ApiError extends Error {
  status: number;

  constructor(status: number, message: string) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

export function getToken(): string | null {
  try {
    return localStorage.getItem(TOKEN_KEY);
  } catch {
    return null;
  }
}

/** Pull a readable message out of the two error shapes the backend uses. */
function errorMessage(status: number, body: unknown): string {
  if (body && typeof body === "object") {
    const { detail, details, error } = body as { detail?: unknown; details?: unknown; error?: unknown };
    if (typeof detail === "string") return detail;
    // Validation errors come back as a list; the first one is enough to show.
    const list = Array.isArray(detail) ? detail : Array.isArray(details) ? details : null;
    const first = list?.[0] as { msg?: unknown } | undefined;
    if (first && typeof first.msg === "string") return first.msg.replace(/^Value error, /, "");
    if (typeof error === "string") return error;
  }
  if (status === 401) return "Please log in again.";
  if (status === 403) return "Your account is not allowed to do this.";
  if (status >= 500) return "The server had a problem. Please try again in a moment.";
  return "The request could not be completed.";
}

/**
 * Call the backend. Sends the access token when the visitor is logged in and
 * turns an error response into an ApiError with the server's own message.
 */
export async function apiFetch<T>(endpoint: string, options: RequestInit = {}): Promise<T> {
  const token = getToken();
  const isForm = typeof FormData !== "undefined" && options.body instanceof FormData;

  let res: Response;
  try {
    res = await fetch(`${API_BASE_URL}${endpoint}`, {
      ...options,
      headers: {
        ...(isForm ? {} : { "Content-Type": "application/json" }),
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
        ...options.headers,
      },
    });
  } catch {
    throw new ApiError(0, "Could not reach the server. Check your connection and try again.");
  }

  if (res.status === 204) return undefined as T;
  const body: unknown = await res.json().catch(() => null);

  if (!res.ok) {
    // An expired or rejected token: forget the session so the site shows "Log in" again.
    if (res.status === 401 && token) {
      localStorage.removeItem(TOKEN_KEY);
      localStorage.removeItem(USER_KEY);
      window.dispatchEvent(new StorageEvent("storage"));
    }
    throw new ApiError(res.status, errorMessage(res.status, body));
  }
  return body as T;
}

/** Tell every open page that events, venues or registrations changed, so lists load again. */
export const DATA_CHANGED = "eventai:data-changed";

export function announceDataChanged() {
  window.dispatchEvent(new Event(DATA_CHANGED));
}
