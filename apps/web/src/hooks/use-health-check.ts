"use client";

import { useEffect, useState } from "react";

import { getHealth } from "@/services/health-service";
import type { HealthResponse } from "@/types/health";

export type HealthCheckState =
  | { status: "checking"; data: null }
  | { status: "online"; data: HealthResponse }
  | { status: "offline"; data: null };

export function useHealthCheck(): HealthCheckState {
  const [state, setState] = useState<HealthCheckState>({
    status: "checking",
    data: null,
  });

  useEffect(() => {
    const controller = new AbortController();
    let active = true;

    getHealth(controller.signal)
      .then((data) => {
        if (active) {
          setState({ status: "online", data });
        }
      })
      .catch(() => {
        if (active && !controller.signal.aborted) {
          setState({ status: "offline", data: null });
        }
      });

    return () => {
      active = false;
      controller.abort();
    };
  }, []);

  return state;
}
