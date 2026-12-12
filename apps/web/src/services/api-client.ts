import { env } from "@/lib/env";
import { getCsrfToken } from "@/lib/csrf";
import { ApiError, isApiErrorPayload } from "@/types/api";

const DEFAULT_TIMEOUT_MS = 10_000;
const SAFE_METHODS = new Set(["GET", "HEAD", "OPTIONS"]);

export interface ApiRequestOptions extends Omit<RequestInit, "body"> {
  body?: unknown;
  timeoutMs?: number;
}

export async function apiRequest<T>(
  path: string,
  options: ApiRequestOptions = {},
): Promise<T> {
  const { body, timeoutMs = DEFAULT_TIMEOUT_MS, headers, ...init } = options;
  const requestHeaders = new Headers(headers);
  requestHeaders.set("Accept", "application/json");

  if (body !== undefined) {
    requestHeaders.set("Content-Type", "application/json");
  }

  const method = (init.method ?? "GET").toUpperCase();
  const csrfToken = getCsrfToken();
  if (csrfToken && !SAFE_METHODS.has(method)) {
    requestHeaders.set("X-CSRF-Token", csrfToken);
  }

  const response = await fetch(`${env.apiBaseUrl}${path}`, {
    ...init,
    credentials: "include",
    headers: requestHeaders,
    body: body === undefined ? undefined : JSON.stringify(body),
    signal: init.signal ?? AbortSignal.timeout(timeoutMs),
  });

  if (response.status === 204) {
    return undefined as T;
  }

  const payload: unknown = await response.json().catch(() => null);

  if (!response.ok) {
    const error = isApiErrorPayload(payload) ? payload.error : null;
    throw new ApiError(error?.message ?? "The API request failed.", {
      status: response.status,
      code: error?.code ?? "http_error",
      details: error?.details,
      requestId: error?.request_id,
    });
  }

  return payload as T;
}
