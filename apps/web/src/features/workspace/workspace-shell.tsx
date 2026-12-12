"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState, type ReactNode } from "react";
import { LogOut, Package, ShieldCheck } from "lucide-react";

import { FormError } from "@/components/auth/form-feedback";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { WorkspaceNav } from "@/features/workspace/workspace-nav";
import { toErrorMessage } from "@/lib/api-errors";
import { logout } from "@/services/auth-service";
import type { Session } from "@/types/auth";

interface WorkspaceShellProps {
  session: Session | null;
  loading: boolean;
  error: string | null;
  title: string;
  description: string;
  children: ReactNode;
}

export function WorkspaceShell({
  session,
  loading,
  error,
  title,
  description,
  children,
}: WorkspaceShellProps) {
  const router = useRouter();
  const [signingOut, setSigningOut] = useState(false);
  const [signOutError, setSignOutError] = useState<string | null>(null);

  async function handleSignOut() {
    setSigningOut(true);
    setSignOutError(null);
    try {
      await logout();
      router.replace("/login");
    } catch (caught) {
      setSignOutError(toErrorMessage(caught, "Unable to sign out."));
      setSigningOut(false);
    }
  }

  if (loading) {
    return (
      <div className="mx-auto flex min-h-screen w-full max-w-6xl items-center justify-center px-4">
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

  return (
    <div className="flex min-h-screen flex-col">
      <header className="sticky top-0 z-50 border-b bg-background/80 backdrop-blur">
        <div className="mx-auto flex w-full max-w-6xl flex-wrap items-center justify-between gap-3 px-4 py-3 sm:px-6">
          <div className="flex items-center gap-4">
            <Link href="/app" className="flex items-center gap-2 font-semibold">
              <span className="flex size-8 items-center justify-center rounded-lg bg-primary text-primary-foreground">
                <Package className="size-4" aria-hidden="true" />
              </span>
              <span>StockFlow</span>
            </Link>
            <WorkspaceNav className="hidden md:flex" />
          </div>

          <div className="flex items-center gap-3">
            <span className="hidden text-sm text-muted-foreground sm:inline">
              {session.user.email}
            </span>
            <Button variant="outline" size="sm" onClick={handleSignOut} disabled={signingOut}>
              <LogOut aria-hidden="true" />
              {signingOut ? "Signing out..." : "Sign out"}
            </Button>
          </div>
        </div>
        <div className="mx-auto w-full max-w-6xl px-4 pb-3 sm:px-6 md:hidden">
          <WorkspaceNav />
        </div>
      </header>

      <main className="mx-auto w-full max-w-6xl flex-1 px-4 py-8 sm:px-6">
        <div className="flex flex-wrap items-end justify-between gap-4">
          <div>
            <p className="text-sm font-medium text-primary">
              {session.active_tenant?.name ?? "No active workspace"}
            </p>
            <h1 className="mt-1 font-heading text-3xl font-semibold tracking-tight">
              {title}
            </h1>
            <p className="mt-2 max-w-2xl text-muted-foreground">{description}</p>
          </div>
          <Badge variant="outline" className="gap-1.5">
            <ShieldCheck className="size-3" aria-hidden="true" />
            Tenant isolated
          </Badge>
        </div>

        {signOutError ? (
          <div className="mt-6">
            <FormError>{signOutError}</FormError>
          </div>
        ) : null}

        {error ? (
          <div className="mt-6">
            <FormError>{error}</FormError>
          </div>
        ) : null}

        {!session.active_tenant ? (
          <Card className="mt-8">
            <CardHeader>
              <CardTitle>Select a workspace</CardTitle>
              <CardDescription>
                Choose one of your memberships on the overview page before using
                catalogue modules.
              </CardDescription>
            </CardHeader>
            <CardContent>
              <Button asChild>
                <Link href="/app">Go to overview</Link>
              </Button>
            </CardContent>
          </Card>
        ) : (
          <div className="mt-8">{children}</div>
        )}
      </main>
    </div>
  );
}
