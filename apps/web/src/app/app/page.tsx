import type { Metadata } from "next";

import { WorkspaceDashboard } from "./workspace-dashboard";

export const metadata: Metadata = {
  title: "Workspace",
  description: "Your StockFlow workspace.",
};

export default function AppPage() {
  return <WorkspaceDashboard />;
}
