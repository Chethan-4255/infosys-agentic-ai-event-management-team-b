"use client";

import Image from "next/image";
import Link from "next/link";
import { ArrowRight } from "lucide-react";
import EventCard, { EventCardSkeleton } from "../../components/events/EventCard";
import AssistantSection from "../../components/home/AssistantSection";
import IndiaExplorer from "../../components/home/IndiaExplorer";
import TeamSection from "../../components/home/TeamSection";
import { getAllEvents, getAllVenues } from "../../services/eventService";
import { useLoad } from "../../lib/useLoad";
import heroPhoto from "../../../public/images/hero.webp";
import hostPhoto from "../../../public/images/host.webp";

export default function HomePage() {
  const events = useLoad("home-events", getAllEvents);
  const venues = useLoad("home-venues", getAllVenues);

  const upcoming = (events.data ?? []).filter((event) => event.status === "UPCOMING");

  return (
    <>
      <section className="relative isolate overflow-hidden bg-night">
        <Image
          src={heroPhoto}
          alt="Students at long tables with laptops during an overnight hackathon"
          fill
          preload
          placeholder="blur"
          sizes="100vw"
          className="object-cover object-[72%_center]"
        />
        {/* Darkens the side the words sit on, so they stay readable over the picture. */}
        <div
          className="absolute inset-0 bg-night/70 lg:bg-transparent lg:bg-[linear-gradient(90deg,rgb(28_30_34/0.94)_0%,rgb(28_30_34/0.78)_36%,rgb(28_30_34/0)_72%)]"
          aria-hidden
        />
        <div className="wrap relative py-20 sm:py-28 lg:py-36">
          <h1 className="max-w-[17ch] text-[38px] text-white sm:text-6xl lg:text-[68px]">Tech events in India, with an AI assistant that registers you</h1>
          <p className="mt-6 max-w-[50ch] text-lg text-night-ink">
            Hackathons, ideathons and AI workshops at campuses and convention centres. Browse them yourself, or tell
            the assistant what you are looking for and let it find the event and register you.
          </p>
          <div className="mt-9 flex flex-col gap-3 sm:flex-row">
            <Link href="#assistant" className="btn btn-primary">
              Ask the assistant
            </Link>
            <Link href="/events" className="btn border-white/40 text-white hover:border-white">
              Browse events
            </Link>
          </div>
        </div>
      </section>

      <AssistantSection />

      <section className="wrap pt-16 lg:pt-20">
        <div className="flex items-end justify-between gap-6">
          <h2 className="text-3xl sm:text-4xl">Upcoming events</h2>
          <Link href="/events" className="link hidden items-center gap-1.5 sm:inline-flex">
            All events <ArrowRight className="h-4 w-4" aria-hidden />
          </Link>
        </div>

        <div className="mt-10 grid gap-6 sm:grid-cols-2 lg:grid-cols-3">
          {events.loading && [0, 1, 2, 3, 4, 5].map((card) => <EventCardSkeleton key={card} />)}
          {upcoming.slice(0, 6).map((event) => (
            <EventCard key={event.id} event={event} />
          ))}
        </div>

        {events.error && (
          <p className="mt-6 text-danger">
            Events could not be loaded.{" "}
            <button type="button" onClick={events.reload} className="link">
              Try again
            </button>
          </p>
        )}

        <Link href="/events" className="btn btn-secondary btn-block mt-8 sm:hidden">
          All events
        </Link>
      </section>

      <div id="across-india" className="scroll-mt-16">
        <IndiaExplorer events={events.data ?? []} venues={venues.data ?? []} loading={events.loading || venues.loading} />
      </div>

      <section className="wrap grid gap-12 pt-24 lg:grid-cols-12">
        <div className="lg:col-span-5">
          <h2 className="text-3xl sm:text-4xl">How registration works</h2>
          <p className="mt-4 max-w-[46ch] text-ink-2">
            One seat per person per event, held in your name. Some events are free; others offer tickets, such
            as Standard or VIP, with the price shown on the event page. You can cancel from your
            registrations page, or by asking the assistant, any time before the event starts.
          </p>
        </div>
        <ol className="border-t border-ink lg:col-span-7">
          {[
            ["Pick an event", "Open any event to see the date, time, venue and how many seats are left, or ask the assistant to find one."],
            ["Log in or sign up", "We ask for an account only at this point, so the seat is tied to you."],
            ["Get your registration number", "The event shows under My registrations straight away, with the number to show at check-in."],
          ].map(([title, body], index) => (
            <li key={title} className="flex gap-6 border-b border-line py-6">
              <span className="num w-6 shrink-0 font-display text-xl font-semibold text-accent">{index + 1}</span>
              <div>
                <h3 className="text-xl font-medium">{title}</h3>
                <p className="mt-1 max-w-[52ch] text-ink-2">{body}</p>
              </div>
            </li>
          ))}
        </ol>
      </section>

      <section className="wrap pt-24">
        <div className="card grid overflow-hidden lg:grid-cols-2">
          <div className="flex flex-col justify-center p-8 sm:p-12">
            <h2 className="text-3xl sm:text-4xl">Hosting an event?</h2>
            <p className="mt-4 max-w-[46ch] text-ink-2">
              Hosts create events, add a picture, watch seats fill up and manage attendees from a separate console, by hand or by telling the assistant.
            </p>
            <div className="mt-8">
              <Link href="/admin/login" className="btn btn-secondary">
                Host log in
              </Link>
            </div>
          </div>
          <div className="relative aspect-[16/10] lg:aspect-auto lg:min-h-[380px]">
            <Image
              src={hostPhoto}
              alt="An organiser with a tablet welcomes two students at an event registration desk"
              fill
              placeholder="blur"
              sizes="(min-width: 1024px) 560px, 100vw"
              className="object-cover"
            />
          </div>
        </div>
      </section>

      <TeamSection />
    </>
  );
}
