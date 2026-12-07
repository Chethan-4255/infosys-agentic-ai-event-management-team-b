import Link from "next/link";
import GitHubMark, { REPO_URL } from "../ui/GitHubMark";

export default function SiteFooter() {
  return (
    <footer className="mt-24 border-t border-line bg-surface">
      <div className="wrap flex flex-col gap-8 py-10 sm:flex-row sm:items-start sm:justify-between">
        <div className="max-w-sm">
          <p className="font-display text-lg font-semibold tracking-tight">
            Event<span className="text-accent">AI</span>
          </p>
          <p className="mt-2 text-sm text-ink-3">
            Tech events and venues in one place, with an AI assistant that does the searching and registering. Built by
            Team B for the Infosys Springboard internship.
          </p>
          <a href={REPO_URL} target="_blank" rel="noreferrer" className="mt-4 inline-flex items-center gap-2 text-[15px] font-medium text-ink-2 hover:text-ink">
            <GitHubMark className="h-[18px] w-[18px]" /> Open on GitHub
          </a>
        </div>

        <nav aria-label="Footer" className="flex gap-16 text-[15px]">
          <ul className="space-y-2">
            <li><Link href="/events" className="text-ink-2 hover:text-ink">Events</Link></li>
            <li><Link href="/venues" className="text-ink-2 hover:text-ink">Venues</Link></li>
            <li><Link href="/registrations" className="text-ink-2 hover:text-ink">My registrations</Link></li>
            <li><Link href="/#team" className="text-ink-2 hover:text-ink">The team</Link></li>
          </ul>
          <ul className="space-y-2">
            <li><Link href="/login" className="text-ink-2 hover:text-ink">Log in</Link></li>
            <li><Link href="/register" className="text-ink-2 hover:text-ink">Sign up</Link></li>
            <li><Link href="/admin/login" className="text-ink-2 hover:text-ink">Host log in</Link></li>
          </ul>
        </nav>
      </div>
      <div className="wrap border-t border-line py-4 text-sm text-ink-3">© 2026 EventAI, Team B</div>
    </footer>
  );
}
