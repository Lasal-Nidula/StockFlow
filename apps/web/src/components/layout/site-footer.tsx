import { siteConfig } from "@/config/site";

export function SiteFooter() {
  return (
    <footer className="border-t">
      <div className="mx-auto flex w-full max-w-6xl flex-col gap-2 px-4 py-8 text-sm text-muted-foreground sm:flex-row sm:items-center sm:justify-between sm:px-6">
        <p>
          {siteConfig.name} · Multi-tenant inventory and order management
        </p>
        <p>Project initialization phase</p>
      </div>
    </footer>
  );
}
