"use client";

import PolicyManager from "../../../../components/admin/PolicyManager";

/**
 * Every policy the assistant answers from: site-wide ones, and those of single venues
 * and events. Venue and event policies can also be managed on that venue's or event's page.
 */
export default function AdminPoliciesPage() {
  return (
    <>
      <h1 className="text-3xl">Policies</h1>
      <p className="mt-1 max-w-[66ch] text-ink-2">
        The rules the assistant answers from. A policy applies to the whole site, to one venue (parking, entry, food) or to
        one event (team size, what to bring). An event follows its own rules, its venue&apos;s rules and the site-wide ones.
        The assistant uses a new policy from the very next question.
      </p>
      <div className="mt-6">
        <PolicyManager emptyText="No policies yet. Add the first one." />
      </div>
    </>
  );
}
