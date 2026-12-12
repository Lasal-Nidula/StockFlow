# Frontend feature modules

Each domain owns its UI and client-side logic:

```
features/<domain>/
├── components/   # Domain-specific composition
├── hooks/        # Domain state and data hooks
├── services/     # Typed API calls for the domain
└── types/        # Domain contracts
```

Shared primitives live in `components/ui`, cross-domain services in
`services`, and shared contracts in `types`. Keep App Router route files
thin; compose feature modules from the route layer. Authentication and
business behavior are intentionally deferred until a later phase.
