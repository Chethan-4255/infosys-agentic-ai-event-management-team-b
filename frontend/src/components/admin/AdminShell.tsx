"use client";

import { useEffect } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { Activity, BookText, Building2, CalendarDays, LayoutGrid, Users } from "lucide-react";
import { useAuth } from "../../context/AuthContext";

const NAV = [
  { href: "/admin", label: "Overview", icon: LayoutGrid },
  { href: "/admin/events", label: "Events", icon: CalendarDays },
  { href: "/admin/venues", label: "Venues", icon: Building2 },
  { href: "/admin/policies", label: "Policies", icon: BookText },
  { href: "/admin/users", label: "Users", icon: Users },
  { href: "/admin/agent-activity", label: "Agent activity", icon: Activity },
];

/**
 * Frame for every host console page. It lets in ADMIN accounts only: anyone else,
 * logged in or not, is sent to the host log in page.
 */
export default function AdminShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const { user, ready, logout } = useAuth();
  const allowed = ready && user?.role === "ADMIN";

  useEffect(() => {
    if (ready && user?.role !== "ADMIN") router.replace("/admin/login");
  }, [ready, user, router]);

  if (!allowed) {
    return <div className="min-h-dvh bg-paper" aria-busy="true" />;
  }

  const isCurrent = (href: string) => (href === "/admin" ? pathname === "/admin" : pathname.startsWith(href));

  return (
    <div className="flex min-h-dvh flex-col lg:flex-row">
      <aside className="bg-night text-night-ink lg:sticky lg:top-0 lg:flex lg:h-dvh lg:w-60 lg:shrink-0 lg:flex-col">
        <div className="flex h-16 items-center justify-between px-5">
          <Link href="/admin" className="font-display text-lg font-semibold tracking-tight text-white">
            Event<span className="text-accent">AI</span> <span className="text-sm font-medium text-night-ink-2">Host</span>
          </Link>
        </div>

        <nav aria-label="Host console" className="flex gap-1 overflow-x-auto px-3 pb-3 lg:flex-col lg:overflow-visible">
          {NAV.map(({ href, label, icon: Icon }) => (
            <Link
              key={href}
              href={href}
              aria-current={isCurrent(href) ? "page" : undefined}
              className="flex h-11 shrink-0 items-center gap-3 rounded-control px-3 text-[15px] font-medium text-night-ink-2 transition-colors duration-150 hover:bg-night-2 hover:text-white aria-[current=page]:bg-night-2 aria-[current=page]:text-white"
            >
              <Icon className="h-4 w-4" aria-hidden />
              {label}
            </Link>
          ))}
        </nav>

        <div className="hidden border-t border-night-2 p-5 lg:mt-auto lg:block">
          <p className="truncate text-[15px] font-medium text-white">{user.name}</p>
          <p className="truncate text-sm text-night-ink-2">{user.email}</p>
          <div className="mt-4 flex flex-col gap-2 text-[15px]">
            <Link href="/" className="text-night-ink-2 hover:text-white">View the site</Link>
            <button
              type="button"
              onClick={() => {
                logout();
                router.replace("/admin/login");
              }}
              className="text-left text-night-ink-2 hover:text-white"
            >
              Log out
            </button>
          </div>
        </div>
      </aside>

      <div className="min-w-0 flex-1">
        <div className="flex items-center justify-end gap-4 border-b border-line bg-surface px-5 py-3 text-[15px] lg:hidden">
          <Link href="/" className="text-ink-2">View the site</Link>
          <button
            type="button"
            onClick={() => {
              logout();
              router.replace("/admin/login");
            }}
            className="font-semibold"
          >
            Log out
          </button>
        </div>
        <main className="mx-auto w-full max-w-[1100px] px-5 py-8 lg:px-10 lg:py-10">{children}</main>
      </div>
    </div>
  );
}
