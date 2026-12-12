"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import {
  BadgeCheck,
  Building2,
  LogOut,
  Package,
  ShieldCheck,
  Users,
} from "lucide-react";

import { FormError } from "@/components/auth/form-feedback";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { WorkspaceNav } from "@/features/workspace/workspace-nav";
import { isUnauthorized, toErrorMessage } from "@/lib/api-errors";
import { getSession, logout, switchTenant } from "@/services/auth-service";
import type { Role, Session } from "@/types/auth";

const ROLE_LABELS: Record<Role, string> = {
  owner: "Owner",
  admin: "Admin",
  manager: "Manager",
  operator: "Operator",
  viewer: "Viewer",
};

export function WorkspaceDashboard() {
  const router = useRouter();

  const [session, setSession] = useState<Session | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [switchingTo, setSwitchingTo] = useState<string | null>(null);
  const [signingOut, setSigningOut] = useState(false);

  useEffect(() => {
    const controller = new AbortController();

    getSession(controller.signal)
      .then((loaded) => {
        setSession(loaded);
        setError(null);
      })
      .catch((caught: unknown) => {
        if (controller.signal.aborted) {
          return;
        }
        if (isUnauthorized(caught)) {
          router.replace("/login?next=/app");
          return;
        }
        setError(toErrorMessage(caught, "Unable to load your workspace."));
      })
      .finally(() => {
        if (!controller.signal.aborted) {
          setLoading(false);
        }
      });

    return () => controller.abort();
  }, [router]);

  async function handleSwitchTenant(tenantId: string) {
    setError(null);
    setSwitchingTo(tenantId);
    try {
      setSession(await switchTenant(tenantId));
    } catch (caught) {
      setError(toErrorMessage(caught, "Unable to switch workspaces."));
    } finally {
      setSwitchingTo(null);
    }
  }

  async function handleSignOut() {
    setError(null);
    setSigningOut(true);
    try {
      await logout();
      router.replace("/login");
    } catch (caught) {
      setError(toErrorMessage(caught, "Unable to sign out."));
      setSigningOut(false);
    }
  }

  if (loading) {
    return (
      <div className="mx-auto flex min-h-screen w-full max-w-5xl items-center justify-center px-4">
        <p className="text-sm text-muted-foreground">Loading your workspace...</p>
      </div>
    );
  }

  if (!session) {
    return (
      <div className="mx-auto flex min-h-screen w-full max-w-md flex-col items-center justify-center gap-4 px-4 text-center">
        <FormError>{error ?? "Your session could not be loaded."}</FormError>
        <Button asChild variant="outline">
          <Link href="/login?next=/app">Back to sign in</Link>
        </Button>
      </div>
    );
  }

  const activeRole = session.memberships.find(
    (membership) => membership.tenant.id === session.active_tenant?.id,
  )?.role;

  return (
    <div className="flex min-h-screen flex-col">
      <header className="sticky top-0 z-50 border-b bg-background/80 backdrop-blur">
        <div className="mx-auto flex h-16 w-full max-w-5xl items-center justify-between gap-4 px-4 sm:px-6">
          <Link href="/app" className="flex items-center gap-2 font-semibold">
            <span className="flex size-8 items-center justify-center rounded-lg bg-primary text-primary-foreground">
              <Package className="size-4" aria-hidden="true" />
            </span>
            <span>StockFlow</span>
            <Badge variant="secondary" className="hidden sm:inline-flex">
              Workspace
            </Badge>
          </Link>

          <div className="flex items-center gap-3">
            <WorkspaceNav className="hidden lg:flex" />
            <span className="hidden text-sm text-muted-foreground sm:inline">
              {session.user.email}
            </span>
            <Button
              variant="outline"
              size="sm"
              onClick={handleSignOut}
              disabled={signingOut}
            >
              <LogOut aria-hidden="true" />
              {signingOut ? "Signing out..." : "Sign out"}
            </Button>
          </div>
        </div>
      </header>

      <main className="mx-auto w-full max-w-5xl flex-1 px-4 py-10 sm:px-6">
        <div className="flex flex-wrap items-end justify-between gap-4">
          <div>
            <p className="text-sm font-medium text-primary">Workspace</p>
            <h1 className="mt-1 font-heading text-3xl font-semibold tracking-tight">
              {session.active_tenant?.name ?? "No active workspace"}
            </h1>
            <p className="mt-2 text-muted-foreground">
              Welcome back, {session.user.display_name}.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <Badge variant="outline" className="gap-1.5">
              <BadgeCheck className="size-3" aria-hidden="true" />
              {session.user.email_verified_at
                ? "Email verified"
                : "Email not verified"}
            </Badge>
            {activeRole ? (
              <Badge variant="secondary">{ROLE_LABELS[activeRole]}</Badge>
            ) : null}
            <Badge variant="outline" className="gap-1.5">
              <ShieldCheck className="size-3" aria-hidden="true" />
              Tenant isolated
            </Badge>
          </div>
        </div>

        {error ? (
          <div className="mt-6">
            <FormError>{error}</FormError>
          </div>
        ) : null}

        <div className="mt-8 grid gap-4 lg:grid-cols-2">
          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                <Building2 className="size-4 text-muted-foreground" aria-hidden="true" />
                Active workspace
              </CardTitle>
              <CardDescription>
                Every request is scoped to the workspace selected on your
                session.
              </CardDescription>
            </CardHeader>
            <CardContent className="grid gap-4">
              {session.active_tenant ? (
                <div className="rounded-lg border bg-muted/40 p-4">
                  <p className="font-medium">{session.active_tenant.name}</p>
                  <p className="mt-1 text-sm text-muted-foreground">
                    /{session.active_tenant.slug}
                  </p>
                </div>
              ) : (
                <p className="text-sm text-muted-foreground">
                  Select one of your memberships below to activate a workspace.
                </p>
              )}

              {session.memberships.length > 1 ? (
                <div className="grid gap-2">
                  <p className="text-sm font-medium">Switch workspace</p>
                  {session.memberships.map((membership) => {
                    const isActive =
                      membership.tenant.id === session.active_tenant?.id;
                    return (
                      <Button
                        key={membership.tenant.id}
                        variant={isActive ? "secondary" : "outline"}
                        className="justify-between"
                        disabled={isActive || switchingTo !== null}
                        onClick={() => handleSwitchTenant(membership.tenant.id)}
                      >
                        <span>{membership.tenant.name}</span>
                        <span className="text-xs text-muted-foreground">
                          {switchingTo === membership.tenant.id
                            ? "Switching..."
                            : ROLE_LABELS[membership.role]}
                        </span>
                      </Button>
                    );
                  })}
                </div>
              ) : null}
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                <Users className="size-4 text-muted-foreground" aria-hidden="true" />
                Your memberships
              </CardTitle>
              <CardDescription>
                Roles determine which actions are available in each workspace.
              </CardDescription>
            </CardHeader>
            <CardContent className="grid gap-3">
              {session.memberships.length === 0 ? (
                <p className="text-sm text-muted-foreground">
                  You do not belong to a workspace yet. Accept an invitation to
                  get started.
                </p>
              ) : (
                session.memberships.map((membership) => (
                  <div
                    key={membership.tenant.id}
                    className="flex items-center justify-between gap-3 rounded-lg border p-3"
                  >
                    <div>
                      <p className="font-medium">{membership.tenant.name}</p>
                      <p className="text-sm text-muted-foreground">
                        /{membership.tenant.slug}
                      </p>
                    </div>
                    <div className="flex items-center gap-2">
                      <Badge variant="outline">{ROLE_LABELS[membership.role]}</Badge>
                      {membership.status === "active" ? (
                        <Badge variant="secondary">Active</Badge>
                      ) : (
                        <Badge variant="destructive">
                          {membership.status === "invited" ? "Invited" : "Suspended"}
                        </Badge>
                      )}
                    </div>
                  </div>
                ))
              )}
            </CardContent>
          </Card>
        </div>

        <Card className="mt-4">
          <CardHeader>
            <CardTitle>Phase 2 catalogue</CardTitle>
            <CardDescription>
              Keep products, warehouses, and suppliers ready for inventory and
              purchasing. Every record stays inside the active workspace.
            </CardDescription>
          </CardHeader>
          <CardContent className="flex flex-wrap gap-2">
            <Button asChild variant="outline">
              <Link href="/app/products">Products</Link>
            </Button>
            <Button asChild variant="outline">
              <Link href="/app/warehouses">Warehouses</Link>
            </Button>
            <Button asChild variant="outline">
              <Link href="/app/suppliers">Suppliers</Link>
            </Button>
          </CardContent>
        </Card>
      </main>
    </div>
  );
}
