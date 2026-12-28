import Link from "next/link";
import type { ReactNode } from "react";
import FitBuddyLogo from "@/components/FitBuddyLogo";

type LegalPageProps = {
  title: string;
  introduction: string;
  updated: string;
  sections: { title: string; body: string[]; action?: ReactNode }[];
  relatedPage: { href: string; label: string };
};

export default function LegalPage({
  title,
  introduction,
  updated,
  sections,
  relatedPage,
}: LegalPageProps) {
  return (
    <main className="relative min-h-screen overflow-hidden bg-[#050505] text-white">
      <div className="pointer-events-none fixed inset-0 opacity-35 [background-image:linear-gradient(to_right,rgba(255,255,255,0.05)_1px,transparent_1px),linear-gradient(to_bottom,rgba(255,255,255,0.05)_1px,transparent_1px)] [background-size:60px_60px]" />
      <div className="pointer-events-none absolute left-[-220px] top-[160px] h-[620px] w-[620px] rounded-full bg-[#d4ff00]/14 blur-[170px]" />
      <div className="pointer-events-none absolute bottom-[-260px] right-[-160px] h-[560px] w-[560px] rounded-full bg-[#f97316]/12 blur-[150px]" />

      <header className="relative mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-4 px-6 py-7 lg:px-10">
        <Link href="/" aria-label="Fit Buddy home">
          <FitBuddyLogo />
        </Link>
        <nav aria-label="Legal pages" className="flex flex-wrap items-center gap-5 text-sm font-bold">
          <Link href={relatedPage.href} className="text-[#d4ff00] hover:underline">
            {relatedPage.label}
          </Link>
          <Link href="/" className="text-[#d7dac6] hover:text-white hover:underline">
            Back home
          </Link>
        </nav>
      </header>

      <article className="relative mx-auto max-w-6xl px-6 pb-20 pt-8 lg:px-10">
        <h1 className="text-4xl font-black tracking-[-0.04em] sm:text-6xl">
          {title}
        </h1>
        <p className="mt-5 max-w-3xl text-lg leading-8 text-[#d7dac6]">{introduction}</p>
        <p className="mt-4 text-sm font-semibold text-[#c5c9ac]">Last updated {updated}</p>

        <div className="mt-10 grid gap-5">
          {sections.map(({ title, body, action }) => (
            <section
              key={title}
              className="rounded-xl border border-white/10 bg-[#121212]/80 p-5 md:p-8"
            >
              <div className="grid gap-4 md:grid-cols-[220px_1fr] md:gap-8">
                <h2 className="text-2xl font-black tracking-tight">{title}</h2>
                <div className="grid gap-4 text-base leading-7 text-[#d7dac6]">
                  {body.map((paragraph) => (
                    <p key={paragraph} className="max-w-[75ch] wrap-anywhere">{paragraph}</p>
                  ))}
                  {action}
                </div>
              </div>
            </section>
          ))}
        </div>
      </article>
    </main>
  );
}
