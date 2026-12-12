# StockFlow Web

Next.js 16 App Router frontend for StockFlow.

- TypeScript, Tailwind CSS 4, shadcn/ui (Radix), Recharts.
- Public landing page with a live API health indicator.
- Auth screens under the `(auth)` route group: `/login`, `/register`,
  `/forgot-password`, `/reset-password`, `/verify-email`, and
  `/invitations/accept`.
- Protected workspace shell at `/app`.
- Catalogue pages at `/app/products`, `/app/warehouses`, and `/app/suppliers`
  with search, filters, sorting, forms, empty states, and role-gated writes.
- Typed API access under `src/services`; the client sends cookies and CSRF
  headers automatically.
- Unit tests with Vitest and E2E tests with Playwright.

```bash
npm run dev
npm run lint
npm run typecheck
npm test
npm run test:e2e
npm run build
```

Configuration is documented in the repository root `README.md` and `docs/`.
