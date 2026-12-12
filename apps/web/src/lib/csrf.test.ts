import { beforeEach, describe, expect, it } from "vitest";

import {
  CSRF_COOKIE_NAME,
  getCsrfToken,
  readCookie,
  setCsrfToken,
} from "@/lib/csrf";

beforeEach(() => {
  setCsrfToken(null);
  document.cookie = `${CSRF_COOKIE_NAME}=; expires=Thu, 01 Jan 1970 00:00:00 GMT; path=/`;
});

describe("readCookie", () => {
  it("returns the requested cookie value", () => {
    const source = `session=abc; ${CSRF_COOKIE_NAME}=token-value; other=1`;

    expect(readCookie(CSRF_COOKIE_NAME, source)).toBe("token-value");
  });

  it("returns null when the cookie is missing", () => {
    expect(readCookie(CSRF_COOKIE_NAME, "session=abc")).toBeNull();
  });

  it("does not match partial cookie names", () => {
    expect(readCookie("csrf", `my_csrf=value; ${CSRF_COOKIE_NAME}=token`)).toBeNull();
  });

  it("decodes URL-encoded values and preserves equals signs", () => {
    expect(readCookie("token", "token=a%3Db%3Dc")).toBe("a=b=c");
  });

  it("returns null without a document or source", () => {
    expect(readCookie(CSRF_COOKIE_NAME, "")).toBeNull();
  });
});

describe("getCsrfToken", () => {
  it("returns the readable cookie value", () => {
    document.cookie = `${CSRF_COOKIE_NAME}=cookie-token; path=/`;

    expect(getCsrfToken()).toBe("cookie-token");
  });

  it("falls back to a remembered token when the cookie is unreadable", () => {
    setCsrfToken("remembered-token");

    expect(getCsrfToken()).toBe("remembered-token");
  });

  it("prefers the cookie over a remembered token", () => {
    document.cookie = `${CSRF_COOKIE_NAME}=cookie-token; path=/`;
    setCsrfToken("remembered-token");

    expect(getCsrfToken()).toBe("cookie-token");
  });

  it("can clear the remembered token", () => {
    setCsrfToken("remembered-token");
    setCsrfToken(null);

    expect(getCsrfToken()).toBeNull();
  });
});
