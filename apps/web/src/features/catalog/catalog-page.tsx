"use client";

import type { ReactNode } from "react";

import { useWorkspaceSession } from "@/features/workspace/use-workspace-session";
import { WorkspaceShell } from "@/features/workspace/workspace-shell";
import { canWriteCatalog } from "@/lib/permissions";

export interface CatalogPageContext {
  tenantId: string;
  canWrite: boolean;
}

interface CatalogPageProps {
  title: string;
  description: string;
  children: (context: CatalogPageContext) => ReactNode;
}

export function CatalogPage({ title, description, children }: CatalogPageProps) {
  const { session, loading, error } = useWorkspaceSession();
  const activeRole = session?.memberships.find(
    (membership) => membership.tenant.id === session.active_tenant?.id,
  )?.role;
  const tenantId = session?.active_tenant?.id;

  return (
    <WorkspaceShell
      session={session}
      loading={loading}
      error={error}
      title={title}
      description={description}
    >
      {tenantId
        ? children({ tenantId, canWrite: canWriteCatalog(activeRole) })
        : null}
    </WorkspaceShell>
  );
}
