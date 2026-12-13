/**
 * Central HTTP client for the FastAPI backend.
 *
 * - Sends JSON, unwraps the {success, data} envelope, raises ApiError.
 * - Attaches the bearer access token.
 * - On 401 with an invalid/expired access token, transparently refreshes
 *   once (single-flight) and retries the original request.
 */
import type { ApiErrorBody, TokenPair } from "./types";
import { ApiError } from "./types";

const API_PREFIX = "/api/v1";
// Retire legacy tokens. Only a non-secret session hint persists in JS storage.
localStorage.removeItem("pn_access_token");
localStorage.removeItem("pn_refresh_token");
let accessToken: string | null = null;
export const tokenStore = {
  access: () => accessToken,
  hasSession: () => localStorage.getItem("pn_session_active") === "yes",
  save(tokens: Pick<TokenPair, "access_token">) {
    accessToken = tokens.access_token;
    localStorage.setItem("pn_session_active", "yes");
  },
  clear() {
    accessToken = null;
    localStorage.removeItem("pn_session_active");
  },
};

export class UnauthorizedError extends ApiError {
  constructor(message = "Not authenticated") {
    super(401, "unauthorized", message);
    this.name = "UnauthorizedError";
  }
}

/** Invoked by the auth store when a refresh fails — used to force logout. */
let onSessionExpired: (() => void) | null = null;
export function setSessionExpiredHandler(fn: () => void) {
  onSessionExpired = fn;
}

interface RequestOptions {
  method?: "GET" | "POST" | "PATCH" | "DELETE";
  body?: unknown;
  query?: Record<string, string | number | boolean | undefined>;
  /** Internal: skip the refresh-on-401 path (used by the refresh call itself). */
  blob?: boolean;
  envelope?: boolean;
  _retry?: boolean;
}

function buildUrl(path: string, query?: RequestOptions["query"]): string {
  const url = `${API_PREFIX}${path}`;
  if (!query) return url;
  const params = new URLSearchParams();
  for (const [k, v] of Object.entries(query)) {
    if (v !== undefined && v !== "") params.set(k, String(v));
  }
  const qs = params.toString();
  return qs ? `${url}?${qs}` : url;
}

let refreshInFlight: Promise<boolean> | null = null;

export async function tryRefresh(): Promise<boolean> {
  if (!refreshInFlight) {
    const rotate = async () => {
      if (!tokenStore.hasSession()) return false;
      try {
        const resp = await fetch(buildUrl("/auth/refresh"), {
          method: "POST",
          headers: { "X-Studio-Session": "cookie" },
        });
        if (!resp.ok) return false;
        const body = (await resp.json()) as { data: { tokens: TokenPair } };
        tokenStore.save(body.data.tokens);
        return true;
      } catch {
        return false;
      }
    };
    refreshInFlight = (
      navigator.locks
        ? navigator.locks.request("studio-refresh", rotate)
        : rotate()
    ).finally(() => {
      refreshInFlight = null;
    });
  }
  return refreshInFlight;
}

async function parseError(resp: Response): Promise<never> {
  let code = "request_failed";
  let message = `Request failed (${resp.status})`;
  let details: ApiErrorBody["error"]["details"];
  try {
    const body = (await resp.json()) as ApiErrorBody;
    if (body?.error) {
      code = body.error.code;
      message = body.error.message;
      details = body.error.details;
      if (Array.isArray(details) && details[0]?.msg)
        message = details[0].loc.slice(1).join(" ") + " ? " + details[0].msg;
    }
  } catch {
    /* non-JSON error body — keep defaults */
  }
  throw new ApiError(resp.status, code, message, details);
}

async function request<T>(
  path: string,
  options: RequestOptions = {},
): Promise<T> {
  const { method = "GET", body, query, _retry } = options;
  const headers: Record<string, string> = { "X-Studio-Session": "cookie" };
  if (body !== undefined && !(body instanceof FormData))
    headers["Content-Type"] = "application/json";
  const access = tokenStore.access();
  if (access) headers["Authorization"] = `Bearer ${access}`;

  const resp = await fetch(buildUrl(path, query), {
    method,
    headers,
    body:
      body instanceof FormData
        ? body
        : body === undefined
          ? undefined
          : JSON.stringify(body),
  });

  if (resp.status === 401 && !_retry && tokenStore.hasSession()) {
    const refreshed = access !== tokenStore.access() || (await tryRefresh());
    if (refreshed) {
      return request<T>(path, { ...options, _retry: true });
    }
    tokenStore.clear();
    onSessionExpired?.();
    throw new UnauthorizedError();
  }

  if (!resp.ok) await parseError(resp);
  if (options.blob) return (await resp.blob()) as T;

  // All backend successes use {success, data} — but tolerate bare payloads.
  const payload = (await resp.json()) as { data?: T } | T;
  if (options.envelope) return payload as T;
  if (
    payload &&
    typeof payload === "object" &&
    "data" in payload &&
    (payload as { data?: T }).data !== undefined
  ) {
    return (payload as { data: T }).data;
  }
  return payload as T;
}

export const api = {
  blob: (path: string) => request<Blob>(path, { blob: true }),
  get: <T>(path: string, query?: RequestOptions["query"]) =>
    request<T>(path, { query }),
  post: <T>(path: string, body?: unknown) =>
    request<T>(path, { method: "POST", body }),
  patch: <T>(path: string, body?: unknown) =>
    request<T>(path, { method: "PATCH", body }),
  delete: <T>(path: string) => request<T>(path, { method: "DELETE" }),
};

/* ---- Paginated list envelope ---- */

export interface Paginated<T> {
  items: T[];
  meta: {
    page: number;
    page_size: number;
    total_items: number;
    total_pages: number;
  };
}

export async function apiList<T>(
  path: string,
  query?: RequestOptions["query"],
): Promise<Paginated<T>> {
  const body = await request<{ data: T[]; meta: Paginated<T>["meta"] }>(path, {
    query,
    envelope: true,
  });
  return { items: body.data, meta: body.meta };
}
