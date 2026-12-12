import { setCsrfToken } from "@/lib/csrf";
import { apiRequest } from "@/services/api-client";
import type {
  AcceptInvitationInput,
  LoginInput,
  MessageResponse,
  RegisterInput,
  Session,
} from "@/types/auth";

function rememberSession(session: Session): Session {
  setCsrfToken(session.csrf_token);
  return session;
}

export async function register(input: RegisterInput): Promise<Session> {
  const session = await apiRequest<Session>("/api/v1/auth/register", {
    method: "POST",
    body: input,
  });
  return rememberSession(session);
}

export async function login(input: LoginInput): Promise<Session> {
  const session = await apiRequest<Session>("/api/v1/auth/login", {
    method: "POST",
    body: input,
  });
  return rememberSession(session);
}

export async function logout(): Promise<void> {
  try {
    await apiRequest<void>("/api/v1/auth/logout", {
      method: "POST",
    });
  } finally {
    setCsrfToken(null);
  }
}

export async function getSession(signal?: AbortSignal): Promise<Session> {
  const session = await apiRequest<Session>("/api/v1/auth/session", {
    cache: "no-store",
    signal,
  });
  return rememberSession(session);
}

export async function switchTenant(tenantId: string): Promise<Session> {
  const session = await apiRequest<Session>("/api/v1/auth/session/tenant", {
    method: "POST",
    body: { tenant_id: tenantId },
  });
  return rememberSession(session);
}

export function requestPasswordReset(email: string): Promise<MessageResponse> {
  return apiRequest<MessageResponse>("/api/v1/auth/password/forgot", {
    method: "POST",
    body: { email },
  });
}

export function resetPassword(
  token: string,
  newPassword: string,
): Promise<void> {
  return apiRequest<void>("/api/v1/auth/password/reset", {
    method: "POST",
    body: { token, new_password: newPassword },
  });
}

export function verifyEmail(token: string): Promise<void> {
  return apiRequest<void>("/api/v1/auth/email/verify", {
    method: "POST",
    body: { token },
  });
}

export async function acceptInvitation(
  input: AcceptInvitationInput,
): Promise<Session> {
  const session = await apiRequest<Session>(
    "/api/v1/auth/invitations/accept",
    {
      method: "POST",
      body: input,
    },
  );
  return rememberSession(session);
}
