"use client";

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useEffect, useRef, useState } from "react";

import { FormError } from "@/components/auth/form-feedback";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardFooter,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { isUnauthorized, toErrorMessage } from "@/lib/api-errors";
import { MIN_PASSWORD_LENGTH } from "@/lib/password-policy";
import { acceptInvitation, getSession } from "@/services/auth-service";

type SessionState = "checking" | "anonymous" | "authenticated";

export function InvitationAcceptForm() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const token = searchParams.get("token") ?? "";

  const started = useRef(false);
  const [sessionState, setSessionState] = useState<SessionState>("checking");
  const [email, setEmail] = useState<string | null>(null);

  const [displayName, setDisplayName] = useState("");
  const [password, setPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [pending, setPending] = useState(false);

  useEffect(() => {
    if (started.current) {
      return;
    }
    started.current = true;

    const controller = new AbortController();
    getSession(controller.signal)
      .then((session) => {
        setEmail(session.user.email);
        setDisplayName(session.user.display_name);
        setSessionState("authenticated");
      })
      .catch((caught: unknown) => {
        if (controller.signal.aborted) {
          return;
        }
        if (!isUnauthorized(caught)) {
          setError(toErrorMessage(caught, "Unable to check your session."));
        }
        setSessionState("anonymous");
      });

    return () => controller.abort();
  }, []);

  async function handleSubmit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);

    if (sessionState === "anonymous") {
      if (password.length < MIN_PASSWORD_LENGTH) {
        setError(`Password must be at least ${MIN_PASSWORD_LENGTH} characters.`);
        return;
      }
      if (password !== confirmPassword) {
        setError("The passwords do not match.");
        return;
      }
      if (!displayName.trim()) {
        setError("Enter your name to create an account.");
        return;
      }
    }

    setPending(true);
    try {
      await acceptInvitation({
        token,
        password: sessionState === "anonymous" ? password : undefined,
        display_name:
          sessionState === "anonymous" ? displayName.trim() : undefined,
      });
      router.replace("/app");
    } catch (caught) {
      setError(toErrorMessage(caught, "Unable to accept this invitation."));
      setPending(false);
    }
  }

  const missingToken = token.length === 0;

  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-xl">Join the workspace</CardTitle>
        <CardDescription>
          {sessionState === "authenticated" && email
            ? `You are signed in as ${email}.`
            : "Create an account to accept your invitation."}
        </CardDescription>
      </CardHeader>
      <CardContent>
        {missingToken ? (
          <FormError>
            This invitation link is missing its token. Open the link from your
            invitation email.
          </FormError>
        ) : sessionState === "checking" ? (
          <p className="text-sm text-muted-foreground">Checking your session...</p>
        ) : (
          <form className="grid gap-4" onSubmit={handleSubmit}>
            {sessionState === "anonymous" ? (
              <>
                <div className="grid gap-2">
                  <Label htmlFor="display-name">Your name</Label>
                  <Input
                    id="display-name"
                    name="display_name"
                    autoComplete="name"
                    required
                    maxLength={120}
                    value={displayName}
                    onChange={(event) => setDisplayName(event.target.value)}
                  />
                </div>

                <div className="grid gap-2">
                  <Label htmlFor="password">Password</Label>
                  <Input
                    id="password"
                    name="password"
                    type="password"
                    autoComplete="new-password"
                    required
                    minLength={MIN_PASSWORD_LENGTH}
                    value={password}
                    onChange={(event) => setPassword(event.target.value)}
                  />
                </div>

                <div className="grid gap-2">
                  <Label htmlFor="confirm-password">Confirm password</Label>
                  <Input
                    id="confirm-password"
                    name="confirm_password"
                    type="password"
                    autoComplete="new-password"
                    required
                    minLength={MIN_PASSWORD_LENGTH}
                    value={confirmPassword}
                    onChange={(event) => setConfirmPassword(event.target.value)}
                  />
                </div>
              </>
            ) : null}

            {error ? <FormError>{error}</FormError> : null}

            <Button type="submit" size="lg" className="w-full" disabled={pending}>
              {pending ? "Accepting..." : "Accept invitation"}
            </Button>
          </form>
        )}
      </CardContent>
      <CardFooter className="justify-center text-sm">
        {sessionState === "authenticated" ? (
          <span className="text-muted-foreground">
            Wrong account?{" "}
            <Link href="/login" className="font-medium text-primary hover:underline">
              Sign in with another email
            </Link>
          </span>
        ) : (
          <span className="text-muted-foreground">
            Already have an account?{" "}
            <Link href="/login" className="font-medium text-primary hover:underline">
              Sign in first
            </Link>
          </span>
        )}
      </CardFooter>
    </Card>
  );
}
