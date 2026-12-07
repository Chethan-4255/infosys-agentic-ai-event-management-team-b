import Image from "next/image";
import Link from "next/link";
import authPhoto from "../../../public/images/auth.webp";

/** Log in and sign up share this layout: the form on one side and, on wide screens, a picture on the other. */
export default function AuthLayout({ children }: { children: React.ReactNode }) {
  return (
    <div className="flex min-h-dvh flex-col">
      <header className="border-b border-line bg-surface">
        <div className="wrap flex h-16 items-center justify-between">
          <Link href="/" className="font-display text-xl font-semibold tracking-tight">
            Event<span className="text-accent">AI</span>
          </Link>
          <Link href="/events" className="text-[15px] font-medium text-ink-2 hover:text-ink">
            Browse events
          </Link>
        </div>
      </header>
      <main className="wrap grid flex-1 items-start gap-16 py-12 sm:py-16 lg:grid-cols-2 lg:items-center">
        <div className="mx-auto w-full max-w-[440px]">{children}</div>
        <div className="relative hidden aspect-[4/5] max-h-[640px] w-full overflow-hidden rounded-card lg:block">
          <Image
            src={authPhoto}
            alt="Three students laughing while they work on one laptop at a hackathon"
            fill
            placeholder="blur"
            sizes="(min-width: 1024px) 540px, 0px"
            className="object-cover"
          />
        </div>
      </main>
    </div>
  );
}
