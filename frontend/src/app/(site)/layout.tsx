import { Suspense } from "react";
import SiteHeader from "../../components/site/SiteHeader";
import SiteFooter from "../../components/site/SiteFooter";
import ChatWidget from "../../components/site/ChatWidget";

/*
  The public site: open to everyone, with a top navigation bar and the assistant
  in the bottom-right corner. Nothing here asks for a login; only registering for an event does.

  The header and the assistant read the current URL, so each sits in its own
  Suspense boundary. That keeps the rest of the page prerendered.
*/
export default function SiteLayout({ children }: { children: React.ReactNode }) {
  return (
    <div className="flex min-h-dvh flex-col">
      <Suspense fallback={<div className="h-16 border-b border-line bg-surface" />}>
        <SiteHeader />
      </Suspense>
      <main className="flex-1">{children}</main>
      <SiteFooter />
      <Suspense fallback={null}>
        <ChatWidget />
      </Suspense>
    </div>
  );
}
