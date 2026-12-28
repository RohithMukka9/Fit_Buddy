import Link from "next/link";
import FitBuddyLogo from "@/components/FitBuddyLogo";
import { siteConfig } from "@/lib/site";

export default function HomePage() {
  const structuredData = [
    {
      "@context": "https://schema.org",
      "@type": "Organization",
      name: siteConfig.name,
      url: siteConfig.url,
      logo: `${siteConfig.url}/brand/fit-buddy-mark.svg`,
      slogan: siteConfig.tagline,
      description: siteConfig.description,
    },
    {
      "@context": "https://schema.org",
      "@type": "WebSite",
      name: siteConfig.name,
      url: siteConfig.url,
      description: siteConfig.description,
      inLanguage: "en-US",
    },
    {
      "@context": "https://schema.org",
      "@type": "SoftwareApplication",
      name: siteConfig.name,
      applicationCategory: "HealthApplication",
      operatingSystem: "Web",
      url: siteConfig.url,
      description: siteConfig.description,
      offers: {
        "@type": "Offer",
        price: "0",
        priceCurrency: "USD",
      },
    },
    {
      "@context": "https://schema.org",
      "@type": "FAQPage",
      mainEntity: [
        {
          "@type": "Question",
          name: "What is Fit Buddy?",
          acceptedAnswer: {
            "@type": "Answer",
            text: "Fit Buddy is an AI fitness companion that helps users plan workouts, track nutrition, complete check-ins, and get coaching based on their profile and progress.",
          },
        },
        {
          "@type": "Question",
          name: "Does Fit Buddy create workout and meal plans?",
          acceptedAnswer: {
            "@type": "Answer",
            text: "Yes. Fit Buddy generates workout plans and meal guidance based on the user's fitness goal, level, body metrics, diet preference, and weekly schedule.",
          },
        },
        {
          "@type": "Question",
          name: "Is Fit Buddy a replacement for medical advice?",
          acceptedAnswer: {
            "@type": "Answer",
            text: "No. Fit Buddy is a fitness planning and tracking application. Users should consult qualified professionals for medical, injury, or nutrition decisions that require clinical guidance.",
          },
        },
      ],
    },
  ];

  return (
    <main className="relative min-h-screen overflow-hidden bg-[#050505] text-white">
      <script
        type="application/ld+json"
        dangerouslySetInnerHTML={{
          __html: JSON.stringify(structuredData).replace(/</g, "\\u003c"),
        }}
      />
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

      <section
        id="about"
        className="relative z-10 mx-auto grid max-w-7xl gap-8 px-6 py-12 lg:grid-cols-[0.85fr_1.15fr] lg:px-10"
      >
        <div>
          <p className="text-xs font-black uppercase tracking-[0.32em] text-[#D4FF00]">
            About Fit Buddy
          </p>
          <h2 className="mt-4 max-w-xl text-4xl font-black leading-tight tracking-[-0.03em] text-white md:text-5xl">
            AI fitness coaching built around your real routine.
          </h2>
        </div>

        <div className="space-y-5 text-base leading-8 text-gray-400">
          <p>
            Fit Buddy combines workout planning, nutrition tracking, daily
            check-ins, progress analytics, and AI Trainer guidance in one
            focused fitness app. It adapts to your goal, experience level,
            workout location, diet preference, and weekly schedule.
          </p>
          <p>
            The app is designed for everyday lifters, beginners, and busy people
            who want clear fitness direction without juggling separate workout,
            meal, and progress tools.
          </p>
        </div>
      </section>

      <section className="relative z-10 mx-auto max-w-7xl px-6 pb-16 lg:px-10">
        <div className="grid gap-5 md:grid-cols-3">
          <FAQCard
            question="What does Fit Buddy track?"
            answer="Workouts, exercise completion, meals, calories, macros, water, weight, sleep, energy, and adherence."
          />
          <FAQCard
            question="How does the AI Trainer help?"
            answer="It answers with context from your profile, workout plan, nutrition logs, check-ins, and recent progress."
          />
          <FAQCard
            question="Who is Fit Buddy for?"
            answer="People who want a premium, practical AI fitness companion for planning, tracking, and staying consistent."
          />
        </div>
      </section>
      <footer className="relative mx-auto flex max-w-7xl flex-wrap gap-6 px-6 pb-10 text-sm font-semibold text-[#c5c9ac] lg:px-10">
        <Link href="/terms" className="hover:text-white hover:underline">
          Terms of Service
        </Link>
        <Link href="/privacy" className="hover:text-white hover:underline">
          Privacy Policy
        </Link>
      </footer>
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

function FAQCard({
  question,
  answer,
}: {
  question: string;
  answer: string;
}) {
  return (
    <article className="rounded-2xl border border-white/10 bg-white/[0.035] p-7 shadow-2xl backdrop-blur-xl">
      <h3 className="text-lg font-black text-white">{question}</h3>
      <p className="mt-3 text-sm leading-6 text-gray-400">{answer}</p>
    </article>
  );
}
