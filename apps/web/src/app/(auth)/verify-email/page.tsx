import type { Metadata } from "next";
import { Suspense } from "react";

import { VerifyEmailStatus } from "./verify-email-status";

export const metadata: Metadata = {
  title: "Verify email",
  description: "Confirm your StockFlow email address.",
};

export default function VerifyEmailPage() {
  return (
    <Suspense fallback={<div className="h-64 animate-pulse rounded-xl bg-muted" />}>
      <VerifyEmailStatus />
    </Suspense>
  );
}
