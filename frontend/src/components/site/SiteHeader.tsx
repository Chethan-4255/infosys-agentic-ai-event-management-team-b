"use client";

import { useState } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { Menu, X } from "lucide-react";
import { useAuth } from "../../context/AuthContext";
import GitHubMark, { REPO_URL } from "../ui/GitHubMark";

const LINKS = [
  { href: "/events", label: "Events" },
  { href: "/venues", label: "Venues" },
];

export default function SiteHeader() {
  const pathname = usePathname();
  const router = useRouter();
  const { user, ready, logout } = useAuth();
  const [menuOpen, setMenuOpen] = useState(false);

  const links = user ? [...LINKS, { href: "/registrations", label: "My registrations" }] : LINKS;
  const isCurrent = (href: string) => pathname === href || pathname.startsWith(`${href}/`);

  const handleLogout = () => {
    logout();
    setMenuOpen(false);
    router.push("/");
  };

  return (
    <header className="sticky top-0 z-40 border-b border-line bg-surface">
      <div className="wrap flex h-16 items-center gap-8">
        <Link href="/" className="font-display text-xl font-semibold tracking-tight" onClick={() => setMenuOpen(false)}>
          Event<span className="text-accent">AI</span>
        </Link>

        <nav aria-label="Main" className="hidden items-center gap-1 sm:flex">
          {links.map((link) => (
            <Link
              key={link.href}
              href={link.href}
              aria-current={isCurrent(link.href) ? "page" : undefined}
              className="relative flex h-16 items-center px-3 text-[15px] font-medium text-ink-2 transition-colors duration-150 hover:text-ink aria-[current=page]:text-ink aria-[current=page]:after:absolute aria-[current=page]:after:inset-x-3 aria-[current=page]:after:bottom-0 aria-[current=page]:after:h-0.5 aria-[current=page]:after:bg-accent"
            >
              {link.label}
            </Link>
          ))}
        </nav>

        {/* The account area keeps its width while the session is being read, so the bar does not jump. */}
        <div className="ml-auto hidden min-h-11 min-w-44 items-center justify-end gap-3 sm:flex">
          {ready && user && (
            <>
              {user.role === "ADMIN" && (
                <Link href="/admin" className="text-[15px] font-medium text-ink-2 hover:text-ink">
                  Host console
                </Link>
              )}
              <span className="max-w-40 truncate text-[15px] text-ink-3">{user.name}</span>
              <button type="button" onClick={handleLogout} className="btn btn-secondary btn-sm">
                Log out
              </button>
            </>
          )}
          {ready && !user && (
            <>
              <Link href="/login" className="px-2 text-[15px] font-semibold text-ink hover:text-accent">
                Log in
              </Link>
              <Link href="/register" className="btn btn-primary btn-sm">
                Sign up
              </Link>
            </>
          )}
        </div>

        <a
          href={REPO_URL}
          target="_blank"
          rel="noreferrer"
          aria-label="Source code on GitHub, opens in a new tab"
          title="Source code on GitHub"
          className="ml-auto flex sm:-ml-4 sm:-mr-2 h-11 w-11 shrink-0 items-center justify-center rounded-control text-ink-2 transition-colors duration-150 hover:bg-paper hover:text-ink"
        >
          <GitHubMark />
        </a>

        <button
          type="button"
          className="flex h-11 w-11 items-center justify-center rounded-control sm:hidden"
          aria-expanded={menuOpen}
          aria-controls="mobile-menu"
          aria-label={menuOpen ? "Close menu" : "Open menu"}
          onClick={() => setMenuOpen((open) => !open)}
        >
          {menuOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
        </button>
      </div>

      {menuOpen && (
        <nav id="mobile-menu" aria-label="Main" className="border-t border-line bg-surface sm:hidden">
          <div className="wrap flex flex-col py-2">
            {links.map((link) => (
              <Link
                key={link.href}
                href={link.href}
                aria-current={isCurrent(link.href) ? "page" : undefined}
                onClick={() => setMenuOpen(false)}
                className="flex h-14 items-center border-b border-line text-base font-medium aria-[current=page]:text-accent"
              >
                {link.label}
              </Link>
            ))}
            {user?.role === "ADMIN" && (
              <Link href="/admin" onClick={() => setMenuOpen(false)} className="flex h-14 items-center border-b border-line text-base font-medium">
                Host console
              </Link>
            )}
            <div className="flex flex-col gap-3 py-4">
              {user ? (
                <>
                  <p className="text-sm text-ink-3">Signed in as {user.name}</p>
                  <button type="button" onClick={handleLogout} className="btn btn-secondary btn-block">
                    Log out
                  </button>
                </>
              ) : (
                <>
                  <Link href="/register" onClick={() => setMenuOpen(false)} className="btn btn-primary btn-block">
                    Sign up
                  </Link>
                  <Link href="/login" onClick={() => setMenuOpen(false)} className="btn btn-secondary btn-block">
                    Log in
                  </Link>
                </>
              )}
            </div>
          </div>
        </nav>
      )}
    </header>
  );
}
