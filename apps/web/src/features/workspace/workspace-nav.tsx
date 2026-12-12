"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

import { cn } from "@/lib/utils";

const LINKS = [
  { href: "/app", label: "Overview" },
  { href: "/app/products", label: "Products" },
  { href: "/app/warehouses", label: "Warehouses" },
  { href: "/app/suppliers", label: "Suppliers" },
];

export function WorkspaceNav({ className }: { className?: string }) {
  const pathname = usePathname();

  return (
    <nav aria-label="Workspace" className={cn("flex flex-wrap items-center gap-1", className)}>
      {LINKS.map((link) => {
        const active =
          link.href === "/app"
            ? pathname === "/app"
            : pathname === link.href || pathname.startsWith(`${link.href}/`);
        return (
          <Link
            key={link.href}
            href={link.href}
            aria-current={active ? "page" : undefined}
            className={cn(
              "rounded-md px-2.5 py-1.5 text-sm font-medium transition-colors",
              active
                ? "bg-secondary text-secondary-foreground"
                : "text-muted-foreground hover:bg-muted hover:text-foreground",
            )}
          >
            {link.label}
          </Link>
        );
      })}
    </nav>
  );
}
