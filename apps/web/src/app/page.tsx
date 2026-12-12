import {
  ArrowRight,
  Boxes,
  Check,
  Database,
  GitBranch,
  Layers,
  Server,
  ShieldCheck,
  Workflow,
} from "lucide-react";

import { SiteFooter } from "@/components/layout/site-footer";
import { SiteHeader } from "@/components/layout/site-header";
import { HealthIndicator } from "@/components/shared/health-indicator";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";

const architecture = [
  {
    icon: Layers,
    title: "Modular monolith",
    description:
      "FastAPI is organized by routes, core, database, models, schemas, services, repositories, middleware, dependencies, and utilities.",
  },
  {
    icon: Boxes,
    title: "Domain-ready",
    description:
      "Authentication, tenants, products, inventory, warehouses, suppliers, purchases, orders, and analytics each have a dedicated module.",
  },
  {
    icon: ShieldCheck,
    title: "Tenant-aware foundations",
    description:
      "Tenant context, tenant-scoped model mixins, and a shared-schema strategy prepare the platform for strict isolation.",
  },
  {
    icon: Workflow,
    title: "Contract-first web app",
    description:
      "Next.js App Router, TypeScript, Tailwind CSS, shadcn/ui, typed services, and Recharts are configured for feature delivery.",
  },
] as const;

const foundationChecks = [
  "Monorepo workspace with separate web and API applications",
  "Environment-based configuration with no committed secrets",
  "PostgreSQL, async SQLAlchemy, and Alembic migration baseline",
  "Docker Compose services with database health checks",
  "GitHub Actions quality gates for frontend and backend",
  "Pytest, Vitest, and Playwright test foundations",
] as const;

const stats = [
  { value: "2", label: "deployable apps" },
  { value: "9", label: "domain modules" },
  { value: "1", label: "shared database" },
  { value: "3", label: "test layers" },
] as const;

export default function Home() {
  return (
    <div className="flex min-h-screen flex-col">
      <SiteHeader />

      <main className="flex-1">
        <section id="overview" className="relative overflow-hidden border-b">
          <div
            aria-hidden="true"
            className="pointer-events-none absolute inset-0 bg-[radial-gradient(ellipse_at_top,oklch(0.95_0.04_167)_0%,transparent_55%)] dark:bg-[radial-gradient(ellipse_at_top,oklch(0.3_0.05_167)_0%,transparent_55%)]"
          />
          <div className="relative mx-auto w-full max-w-6xl px-4 py-20 sm:px-6 lg:py-28">
            <Badge variant="outline" className="mb-6 bg-background/70">
              Multi-tenant SaaS foundation
            </Badge>
            <h1 className="max-w-3xl font-heading text-4xl leading-tight font-semibold tracking-tight text-balance sm:text-5xl lg:text-6xl">
              Inventory and orders, designed for every tenant.
            </h1>
            <p className="mt-6 max-w-2xl text-lg leading-relaxed text-muted-foreground">
              StockFlow is a production-oriented foundation for inventory and
              order management. This initialization phase establishes the
              architecture, tooling, and quality gates before business features
              are implemented.
            </p>

            <div className="mt-8 flex flex-wrap items-center gap-3">
              <Button asChild size="lg">
                <a href="#system-status">
                  View system status
                  <ArrowRight aria-hidden="true" />
                </a>
              </Button>
              <Button asChild size="lg" variant="outline">
                <a href="#foundation">Explore the foundation</a>
              </Button>
            </div>

            <dl className="mt-16 grid max-w-3xl grid-cols-2 gap-6 border-t pt-8 sm:grid-cols-4">
              {stats.map((stat) => (
                <div key={stat.label}>
                  <dt className="text-sm text-muted-foreground">{stat.label}</dt>
                  <dd className="mt-1 text-3xl font-semibold tracking-tight">
                    {stat.value}
                  </dd>
                </div>
              ))}
            </dl>
          </div>
        </section>

        <section id="foundation" className="border-b py-20">
          <div className="mx-auto w-full max-w-6xl px-4 sm:px-6">
            <div className="max-w-2xl">
              <p className="text-sm font-medium text-primary">Architecture</p>
              <h2 className="mt-2 font-heading text-3xl font-semibold tracking-tight">
                Built for separation of concerns
              </h2>
              <p className="mt-3 text-muted-foreground">
                The frontend and backend stay independently deployable while
                sharing conventions, contracts, and an environment-driven
                workflow.
              </p>
            </div>

            <div className="mt-10 grid gap-4 md:grid-cols-2">
              {architecture.map((item) => (
                <Card key={item.title}>
                  <CardHeader>
                    <span className="mb-2 flex size-9 items-center justify-center rounded-lg bg-primary/10 text-primary">
                      <item.icon className="size-4" aria-hidden="true" />
                    </span>
                    <CardTitle>{item.title}</CardTitle>
                    <CardDescription>{item.description}</CardDescription>
                  </CardHeader>
                </Card>
              ))}
            </div>
          </div>
        </section>

        <section id="system-status" className="py-20">
          <div className="mx-auto grid w-full max-w-6xl gap-8 px-4 sm:px-6 lg:grid-cols-[1.1fr_0.9fr]">
            <div>
              <p className="text-sm font-medium text-primary">System status</p>
              <h2 className="mt-2 font-heading text-3xl font-semibold tracking-tight">
                Foundation verification
              </h2>
              <p className="mt-3 max-w-xl text-muted-foreground">
                The API health indicator calls the backend liveness endpoint.
                Business endpoints and authentication are intentionally not
                implemented in this phase.
              </p>

              <div className="mt-8 grid gap-3">
                {foundationChecks.map((check) => (
                  <div key={check} className="flex items-start gap-3 text-sm">
                    <span className="mt-0.5 flex size-5 shrink-0 items-center justify-center rounded-full bg-emerald-500/10 text-emerald-700 dark:text-emerald-400">
                      <Check className="size-3" aria-hidden="true" />
                    </span>
                    <span>{check}</span>
                  </div>
                ))}
              </div>
            </div>

            <Card className="h-fit">
              <CardHeader>
                <CardTitle>Live services</CardTitle>
                <CardDescription>
                  Liveness checks do not touch the database.
                </CardDescription>
              </CardHeader>
              <CardContent className="grid gap-4">
                <HealthIndicator />
                <div className="grid gap-3 rounded-lg border bg-muted/40 p-4 text-sm">
                  <div className="flex items-center gap-2">
                    <Server className="size-4 text-muted-foreground" aria-hidden="true" />
                    <span className="font-medium">FastAPI</span>
                    <span className="ml-auto text-muted-foreground">
                      /api/v1/health
                    </span>
                  </div>
                  <div className="flex items-center gap-2">
                    <Database
                      className="size-4 text-muted-foreground"
                      aria-hidden="true"
                    />
                    <span className="font-medium">PostgreSQL</span>
                    <span className="ml-auto text-muted-foreground">
                      Compose service
                    </span>
                  </div>
                  <div className="flex items-center gap-2">
                    <GitBranch
                      className="size-4 text-muted-foreground"
                      aria-hidden="true"
                    />
                    <span className="font-medium">CI</span>
                    <span className="ml-auto text-muted-foreground">
                      GitHub Actions
                    </span>
                  </div>
                </div>
              </CardContent>
            </Card>
          </div>
        </section>
      </main>

      <SiteFooter />
    </div>
  );
}
