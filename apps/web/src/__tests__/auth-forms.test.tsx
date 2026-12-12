import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { ForgotPasswordForm } from "@/app/(auth)/forgot-password/forgot-password-form";
import { RegisterForm } from "@/app/(auth)/register/register-form";
import { ApiError } from "@/types/api";

const navigation = vi.hoisted(() => ({ replace: vi.fn() }));
const services = vi.hoisted(() => ({
  register: vi.fn(),
  requestPasswordReset: vi.fn(),
}));

vi.mock("next/navigation", () => ({
  useRouter: () => ({ replace: navigation.replace }),
  useSearchParams: () => new URLSearchParams(),
}));

vi.mock("@/services/auth-service", () => services);

beforeEach(() => {
  navigation.replace.mockReset();
  services.register.mockReset();
  services.requestPasswordReset.mockReset();
});

function fillRegistration(passwords: [string, string]) {
  fireEvent.change(screen.getByLabelText("Your name"), {
    target: { value: "Alex Morgan" },
  });
  fireEvent.change(screen.getByLabelText("Workspace name"), {
    target: { value: "Acme Supply Co." },
  });
  fireEvent.change(screen.getByLabelText("Work email"), {
    target: { value: "owner@example.com" },
  });
  fireEvent.change(screen.getByLabelText(/^Password$/), {
    target: { value: passwords[0] },
  });
  fireEvent.change(screen.getByLabelText("Confirm password"), {
    target: { value: passwords[1] },
  });
}

function submit(form: HTMLElement | null) {
  if (!form) {
    throw new Error("Form not found");
  }
  fireEvent.submit(form);
}

describe("RegisterForm", () => {
  it("rejects mismatched passwords before calling the API", async () => {
    render(<RegisterForm />);
    fillRegistration(["a-long-password", "a-different-password"]);

    submit(screen.getByRole("button", { name: "Create workspace" }).closest("form"));

    expect(await screen.findByRole("alert")).toHaveTextContent(
      "The passwords do not match.",
    );
    expect(services.register).not.toHaveBeenCalled();
  });

  it("creates the workspace and opens the app shell", async () => {
    services.register.mockResolvedValue({ user: {}, memberships: [] });
    render(<RegisterForm />);
    fillRegistration(["a-long-password", "a-long-password"]);

    submit(screen.getByRole("button", { name: "Create workspace" }).closest("form"));

    expect(services.register).toHaveBeenCalledWith({
      email: "owner@example.com",
      password: "a-long-password",
      display_name: "Alex Morgan",
      tenant_name: "Acme Supply Co.",
    });
    await waitFor(() =>
      expect(navigation.replace).toHaveBeenCalledWith("/app"),
    );
  });

  it("shows the API error message", async () => {
    services.register.mockRejectedValue(
      new ApiError("An account with this email already exists.", {
        status: 409,
        code: "email_in_use",
      }),
    );
    render(<RegisterForm />);
    fillRegistration(["a-long-password", "a-long-password"]);

    submit(screen.getByRole("button", { name: "Create workspace" }).closest("form"));

    expect(await screen.findByRole("alert")).toHaveTextContent(
      "An account with this email already exists.",
    );
  });
});

describe("ForgotPasswordForm", () => {
  it("requests a reset link and confirms without revealing account existence", async () => {
    services.requestPasswordReset.mockResolvedValue({
      message: "If an account exists...",
    });
    render(<ForgotPasswordForm />);

    fireEvent.change(screen.getByLabelText("Email"), {
      target: { value: " owner@example.com " },
    });
    fireEvent.submit(screen.getByRole("button", { name: "Send reset link" }));

    expect(services.requestPasswordReset).toHaveBeenCalledWith("owner@example.com");
    expect(
      await screen.findByText(
        "If an account exists for that email, a reset link has been sent.",
      ),
    ).toBeInTheDocument();
  });
});
