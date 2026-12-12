"use client";

import { usePathname, useRouter } from "next/navigation";
import { useEffect, useState } from "react";

import { isUnauthorized, toErrorMessage } from "@/lib/api-errors";
import { getSession } from "@/services/auth-service";
import type { Session } from "@/types/auth";

interface WorkspaceSessionState {
  session: Session | null;
  loading: boolean;
  error: string | null;
}

export function useWorkspaceSession(): WorkspaceSessionState {
  const router = useRouter();
  const pathname = usePathname();
  const [session, setSession] = useState<Session | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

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
          router.replace(`/login?next=${encodeURIComponent(pathname)}`);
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
  }, [pathname, router]);

  return { session, loading, error };
}
