import { Suspense } from "react";
import EventDetail, { EventDetailSkeleton } from "../../../../components/events/EventDetail";

// The event id is only known when the page is requested, so the part that reads it
// sits inside Suspense and the rest of the page can be prerendered.
export default function EventPage({ params }: { params: Promise<{ id: string }> }) {
  return (
    <Suspense fallback={<EventDetailSkeleton />}>
      <EventDetail params={params} />
    </Suspense>
  );
}
