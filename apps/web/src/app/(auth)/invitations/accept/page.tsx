import type { Metadata } from "next";
import { Suspense } from "react";

import { InvitationAcceptForm } from "./invitation-accept-form";

export const metadata: Metadata = {
  title: "Accept invitation",
  description: "Join a StockFlow workspace.",
};

export default function AcceptInvitationPage() {
  return (
    <Suspense fallback={<div className="h-96 animate-pulse rounded-xl bg-muted" />}>
      <InvitationAcceptForm />
    </Suspense>
  );
}
