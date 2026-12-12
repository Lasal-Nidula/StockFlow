import { apiRequest } from "@/services/api-client";
import type { HealthResponse } from "@/types/health";

export function getHealth(signal?: AbortSignal): Promise<HealthResponse> {
  return apiRequest<HealthResponse>("/api/v1/health", {
    cache: "no-store",
    signal,
  });
}
