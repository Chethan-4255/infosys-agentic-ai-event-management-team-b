import { Suspense } from "react";
import AdminShell from "../../../components/admin/AdminShell";
import ChatWidget from "../../../components/site/ChatWidget";

// The console shows nothing until the browser has confirmed a host is logged in, so it
// cannot be prerendered. This tells Next not to check it for instant navigation.
export const instant = false;

// The console has its own frame and its own access check, apart from the public site.
// The shell reads the current URL, so it sits inside Suspense. The assistant is here too:
// for a host it can create, change and cancel events and manage venues.
export default function AdminConsoleLayout({ children }: { children: React.ReactNode }) {
  return (
    <Suspense fallback={<div className="min-h-dvh bg-paper" />}>
      <AdminShell>
        {children}
        <ChatWidget />
      </AdminShell>
    </Suspense>
  );
}
