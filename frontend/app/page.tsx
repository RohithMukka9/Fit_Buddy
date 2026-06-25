import Link from "next/link";
import FitBuddyLogo from "@/components/FitBuddyLogo";

export default function HomePage() {
  return (
    <main className="relative min-h-screen overflow-hidden bg-[#050505] text-white">
      <div className="pointer-events-none fixed inset-0 opacity-40 [background-image:linear-gradient(to_right,rgba(255,255,255,0.05)_1px,transparent_1px),linear-gradient(to_bottom,rgba(255,255,255,0.05)_1px,transparent_1px)] [background-size:60px_60px]" />

      <div className="pointer-events-none absolute left-[-160px] top-[120px] h-[720px] w-[720px] rounded-full bg-[#D4FF00]/20 blur-[180px]" />
      <div className="pointer-events-none absolute bottom-[-220px] right-[-120px] h-[520px] w-[520px] rounded-full bg-[#D4FF00]/10 blur-[150px]" />

      <header className="relative z-20 mx-auto flex max-w-7xl items-center justify-between px-6 py-7 lg:px-10">
        <Link
          href="/"
          className="transition hover:scale-[1.02]"
          aria-label="Fit Buddy home"
        >
          <FitBuddyLogo showTagline />
        </Link>

        <nav className="hidden items-center gap-10 md:flex">
          <a
            href="#features"
            className="text-sm font-semibold text-gray-400 transition hover:text-white"
          >
            Features
          </a>
          <a
            href="#about"
            className="text-sm font-semibold text-gray-400 transition hover:text-white"
          >
            About
          </a>
        </nav>

        <div className="flex items-center gap-4">
          <Link
            href="/signin"
            className="hidden text-sm font-bold text-white transition hover:text-[#D4FF00] sm:block"
          >
            Sign In
          </Link>

          <Link
            href="/signup"
            className="rounded-xl bg-[#D4FF00] px-6 py-3 text-sm font-black text-black transition hover:scale-105 hover:brightness-110"
          >
            Sign Up <span className="ml-1">&gt;</span>
          </Link>
        </div>
      </header>

      <section className="relative z-10 mx-auto grid min-h-[70vh] max-w-7xl grid-cols-1 items-center gap-12 px-6 pb-10 pt-8 lg:grid-cols-2 lg:px-10 lg:pt-14">
        <div>
          <h1 className="max-w-2xl text-[4.5rem] font-black leading-[0.9] tracking-[-0.04em] text-white md:text-[6.5rem] lg:text-[7.2rem]">
            Fit Buddy
            <br />
            AI fitness
            <br />
            companion.
          </h1>

          <p className="mt-8 max-w-lg text-lg font-medium leading-8 text-gray-400 md:text-xl">
            Powerful workout, meal, and progress coaching built around your daily fitness rhythm.
          </p>

          <div className="mt-10 flex flex-wrap gap-4">
            <Link
              href="/signup"
              className="flex h-14 items-center justify-center rounded-xl bg-[#D4FF00] px-9 text-base font-black text-black transition hover:scale-105 hover:brightness-110"
            >
              Sign Up <span className="ml-2 text-xl">&gt;</span>
            </Link>

            <Link
              href="/signin"
              className="flex h-14 items-center justify-center rounded-xl border border-white/15 bg-white/[0.04] px-9 text-base font-black text-white backdrop-blur-xl transition hover:bg-white/10"
            >
              Sign In
            </Link>
          </div>
        </div>

        <div className="relative hidden items-center justify-center lg:flex">
          <div className="absolute h-[520px] w-[520px] rounded-full bg-[#D4FF00]/20 blur-[130px]" />

          <div className="relative flex h-[440px] w-full max-w-[620px] items-center justify-center overflow-hidden rounded-[2rem] bg-[#D4FF00]/5">
            <div className="absolute inset-0 bg-gradient-to-br from-[#D4FF00]/10 via-transparent to-transparent" />

            <img
              src="/brand/fit-buddy-logo-stacked.svg"
              alt="Fit Buddy logo lockup"
              className="relative z-10 h-[92%] w-[92%] object-contain drop-shadow-[0_0_55px_rgba(212,255,0,0.25)]"
            />
          </div>
        </div>
      </section>

      <section
        id="features"
        className="relative z-10 mx-auto max-w-7xl px-6 pb-10 pt-6 lg:px-10"
      >
        <div className="grid grid-cols-1 gap-5 md:grid-cols-3">
          <FeatureCard
            icon="assignment"
            title="Smart plans"
            description="AI-generated workouts and meal plans built around you."
          />
          <FeatureCard
            icon="forum"
            title="Real-time trainer"
            description="Get feedback and adjustments that keep you progressing."
          />
          <FeatureCard
            icon="monitoring"
            title="Track everything"
            description="Monitor workouts, nutrition, recovery and results in one place."
          />
        </div>
      </section>
    </main>
  );
}

function FeatureCard({
  icon,
  title,
  description,
}: {
  icon: string;
  title: string;
  description: string;
}) {
  return (
    <div className="rounded-2xl border border-white/10 bg-white/[0.035] p-7 shadow-2xl backdrop-blur-xl transition hover:border-[#D4FF00]/30 hover:bg-white/[0.055]">
      <div className="mb-6 flex h-12 w-12 items-center justify-center rounded-xl border border-white/10 bg-black/40 text-2xl font-black text-[#D4FF00]">
        <span className="material-symbols-rounded">{icon}</span>
      </div>

      <h3 className="text-xl font-black text-white">{title}</h3>

      <p className="mt-3 max-w-xs text-sm leading-6 text-gray-400">
        {description}
      </p>
    </div>
  );
}
