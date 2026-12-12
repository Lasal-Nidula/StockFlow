export type Role = "owner" | "admin" | "manager" | "operator" | "viewer";

export type MembershipStatus = "invited" | "active" | "suspended";

export type UserStatus = "active" | "suspended" | "deleted";

export interface AuthUser {
  id: string;
  email: string;
  display_name: string;
  status: UserStatus;
  email_verified_at: string | null;
}

export interface TenantSummary {
  id: string;
  name: string;
  slug: string;
  status: "active" | "suspended" | "pending_deletion";
}

export interface MembershipSummary {
  tenant: TenantSummary;
  role: Role;
  status: MembershipStatus;
}

export interface Session {
  user: AuthUser;
  active_tenant: TenantSummary | null;
  memberships: MembershipSummary[];
  csrf_token: string | null;
}

export interface LoginInput {
  email: string;
  password: string;
}

export interface RegisterInput {
  email: string;
  password: string;
  display_name: string;
  tenant_name: string;
}

export interface AcceptInvitationInput {
  token: string;
  password?: string;
  display_name?: string;
}

export interface MessageResponse {
  message: string;
}
