"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useAuth } from "@/components/auth-context";
import { useJobs } from "@/components/jobs-context";

const links = [
  { href: "/dashboard", label: "Dashboard" },
  { href: "/import", label: "Import" },
  { href: "/search", label: "Search" },
  { href: "/jobs", label: "Jobs" },
  { href: "/settings", label: "Settings" },
  { href: "/plugins", label: "Plugins" },
];

export function AppShell({ children }: Readonly<{ children: React.ReactNode }>) {
  const pathname = usePathname();
  const router = useRouter();
  const { session, logout } = useAuth();
  const { jobs } = useJobs();

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="brand">
          <span className="eyebrow">Modular Ingestion</span>
          <h1>Music Pipeline</h1>
          <p>
            Signed in as <strong>{session?.user_id}</strong>
          </p>
        </div>
        <nav className="nav">
          {links.map((link) => (
            <Link key={link.href} href={link.href} data-active={pathname === link.href}>
              <span>{link.label}</span>
              {link.href === "/jobs" ? <span>{jobs.length}</span> : null}
            </Link>
          ))}
          <button
            type="button"
            onClick={() => {
              logout();
              router.replace("/login");
            }}
          >
            <span>Log out</span>
            <span>Exit</span>
          </button>
        </nav>
      </aside>
      <main className="main">{children}</main>
    </div>
  );
}
