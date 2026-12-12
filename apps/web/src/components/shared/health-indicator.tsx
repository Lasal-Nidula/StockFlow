"use client";

import { CircleAlert, CircleCheck, LoaderCircle } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { useHealthCheck } from "@/hooks/use-health-check";
import { env } from "@/lib/env";
import { cn } from "@/lib/utils";

export function HealthIndicator() {
  const health = useHealthCheck();

  if (health.status === "checking") {
    return (
      <div className="flex flex-wrap items-center gap-2" aria-live="polite">
        <Badge variant="secondary" className="gap-1.5">
          <LoaderCircle className="animate-spin" />
          Checking API
        </Badge>
        <span className="text-xs text-muted-foreground">
          Contacting {env.apiBaseUrl}
        </span>
      </div>
    );
  }

  if (health.status === "offline") {
    return (
      <div className="flex flex-wrap items-center gap-2" aria-live="polite">
        <Badge variant="destructive" className="gap-1.5">
          <CircleAlert />
          API offline
        </Badge>
        <span className="text-xs text-muted-foreground">
          Start the API at {env.apiBaseUrl}
        </span>
      </div>
    );
  }

  return (
    <div className="flex flex-wrap items-center gap-2" aria-live="polite">
      <Badge
        variant="outline"
        className={cn("gap-1.5 border-emerald-500/30 text-emerald-700 dark:text-emerald-400")}
      >
        <CircleCheck />
        API online
      </Badge>
      <span className="text-xs text-muted-foreground">
        {health.data.service} v{health.data.version} · {health.data.environment}
      </span>
    </div>
  );
}
