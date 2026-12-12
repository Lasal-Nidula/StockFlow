export const CSRF_COOKIE_NAME = "stockflow_csrf";

let storedCsrfToken: string | null = null;

export function readCookie(name: string, cookieSource?: string): string | null {
  const source =
    cookieSource ?? (typeof document === "undefined" ? "" : document.cookie);

  if (!source) {
    return null;
  }

  for (const part of source.split(";")) {
    const [rawName, ...rest] = part.trim().split("=");
    if (rawName !== name) {
      continue;
    }
    const value = rest.join("=");
    try {
      return decodeURIComponent(value);
    } catch {
      return value;
    }
  }

  return null;
}

/**
 * Remember the CSRF token returned by the API.
 *
 * The token lives in a readable cookie on the API origin. When the web app is
 * served from a different host, that cookie is unreadable from the browser, so
 * the session response carries the token as a fallback for the current page.
 */
export function setCsrfToken(token: string | null | undefined): void {
  storedCsrfToken = token ?? null;
}

export function getCsrfToken(): string | null {
  return readCookie(CSRF_COOKIE_NAME) ?? storedCsrfToken;
}
