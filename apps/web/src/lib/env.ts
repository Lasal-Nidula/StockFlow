/**
 * Public runtime configuration.
 *
 * Only values prefixed with NEXT_PUBLIC_ are exposed to the browser. The
 * fallback exists for local development; deployed environments must provide
 * the URL explicitly.
 */
const apiBaseUrl = (
  process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000"
).replace(/\/+$/, "");

export const env = Object.freeze({
  apiBaseUrl,
  appEnv: process.env.NEXT_PUBLIC_APP_ENV ?? "development",
  isProduction: process.env.NODE_ENV === "production",
});
