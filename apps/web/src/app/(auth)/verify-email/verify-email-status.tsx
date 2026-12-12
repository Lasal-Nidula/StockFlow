"use client";

import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { useEffect, useRef, useState } from "react";

import { FormError, FormSuccess } from "@/components/auth/form-feedback";
import {
  Card,
  CardContent,
  CardDescription,
  CardFooter,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { toErrorMessage } from "@/lib/api-errors";
import { verifyEmail } from "@/services/auth-service";

type VerificationState = "verifying" | "success" | "error";

export function VerifyEmailStatus() {
  const searchParams = useSearchParams();
  const token = searchParams.get("token") ?? "";

  const started = useRef(false);
  const [state, setState] = useState<VerificationState>("verifying");
  const [message, setMessage] = useState<string | null>(null);

  useEffect(() => {
    if (!token || started.current) {
      return;
    }
    started.current = true;

    verifyEmail(token)
      .then(() => setState("success"))
      .catch((caught: unknown) => {
        setMessage(toErrorMessage(caught, "This verification link is invalid."));
        setState("error");
      });
  }, [token]);

  const missingToken = token.length === 0;

  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-xl">Email verification</CardTitle>
        <CardDescription>
          Confirming your address keeps your workspace secure.
        </CardDescription>
      </CardHeader>
      <CardContent className="grid gap-4">
        {missingToken ? (
          <FormError>
            This verification link is missing its token. Open the link from your
            welcome email.
          </FormError>
        ) : state === "success" ? (
          <FormSuccess>Your email address has been verified.</FormSuccess>
        ) : state === "error" ? (
          <FormError>{message ?? "This verification link is invalid."}</FormError>
        ) : (
          <p className="text-sm text-muted-foreground">
            Verifying your email address...
          </p>
        )}
      </CardContent>
      <CardFooter className="justify-center text-sm">
        <Link href="/app" className="font-medium text-primary hover:underline">
          Continue to your workspace
        </Link>
      </CardFooter>
    </Card>
  );
}
