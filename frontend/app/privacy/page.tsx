import type { Metadata } from "next";
import Link from "next/link";
import FitBuddyLogo from "@/components/FitBuddyLogo";
import { siteConfig } from "@/lib/site";

export const metadata: Metadata = {
  title: "Privacy Policy",
  description:
    "Fit Buddy privacy policy covering account, fitness, nutrition, workout, wearable, and AI coaching data.",
  alternates: {
    canonical: "/privacy",
  },
  openGraph: {
    title: "Privacy Policy | Fit Buddy",
    description:
      "How Fit Buddy collects, uses, and protects fitness profile, workout, diet, and wearable integration data.",
    url: `${siteConfig.url}/privacy`,
  },
};

const policySections = [
  {
    title: "Information we collect",
    body: [
      "Fit Buddy may collect account information such as your name and email address.",
      "We may collect fitness profile information such as age, height, weight, goal, activity level, injuries, diet preference, and training experience.",
      "We may collect workout plan, workout completion, diet plan, meal logging, check-in, progress, and coaching information that you enter or generate in the app.",
    ],
  },
  {
    title: "Wearable and health platform data",
    body: [
      "If you connect a wearable provider or health platform, Fit Buddy may collect data from providers such as WHOOP, Fitbit, or Health Connect.",
      "Wearable data may include sleep, recovery, HRV, resting heart rate, workouts, calories, steps, strain, body measurements, activity data, and similar health or fitness signals made available by the provider.",
      "You can use Fit Buddy without connecting a wearable integration, but some adaptive insights may not be available.",
    ],
  },
  {
    title: "How we use your data",
    body: [
      "Fit Buddy uses your information to personalize dashboard insights, workout plans, diet recommendations, readiness scores, progress analysis, and AI coaching.",
      "Wearable data is used only to make Fit Buddy more adaptive to your recovery, activity, sleep, training, and consistency patterns.",
      "We may also use aggregated app behavior to improve reliability, safety, and product quality, without selling your personal data.",
    ],
  },
  {
    title: "AI coaching",
    body: [
      "The AI coaching experience may use your profile, workout history, diet logs, check-ins, wearable summaries, and recent progress to provide more relevant guidance.",
      "Fit Buddy is not a medical provider. AI coaching is for fitness planning and general wellness support, not diagnosis, treatment, or emergency care.",
    ],
  },
  {
    title: "Sharing and selling data",
    body: [
      "Fit Buddy does not sell your personal data.",
      "We do not expose wearable provider access tokens to the frontend. Provider tokens are used only to connect, refresh, and sync wearable data for your account.",
      "We may share data only when needed to operate the app, comply with law, protect safety, or use trusted infrastructure providers that help run Fit Buddy.",
    ],
  },
  {
    title: "Your controls",
    body: [
      "You may disconnect wearable integrations from your Fit Buddy profile. Disconnecting stops future syncs from that provider.",
      "You can request deletion of your account data, fitness profile, workout data, diet data, wearable data, and related records by contacting us.",
      "Some information may be retained temporarily when required for security, legal compliance, backup recovery, or abuse prevention.",
    ],
  },
  {
    title: "Data security",
    body: [
      "We use reasonable technical and organizational measures to protect your information.",
      "No online service can guarantee perfect security, so you should use a strong password and protect access to your email and devices.",
    ],
  },
  {
    title: "Contact",
    body: [
      "For privacy questions or deletion requests, contact us at krishnarohithmukka09@gmail.com.",
    ],
  },
];

export default function PrivacyPage() {
  return (
    <main className="relative min-h-screen overflow-hidden bg-[#050505] text-white">
      <div className="pointer-events-none fixed inset-0 opacity-35 [background-image:linear-gradient(to_right,rgba(255,255,255,0.05)_1px,transparent_1px),linear-gradient(to_bottom,rgba(255,255,255,0.05)_1px,transparent_1px)] [background-size:60px_60px]" />
      <div className="pointer-events-none absolute left-[-220px] top-[160px] h-[620px] w-[620px] rounded-full bg-[#d4ff00]/14 blur-[170px]" />
      <div className="pointer-events-none absolute bottom-[-260px] right-[-160px] h-[560px] w-[560px] rounded-full bg-[#f97316]/12 blur-[150px]" />

      <header className="relative z-10 mx-auto flex max-w-6xl items-center justify-between px-6 py-7 lg:px-10">
        <Link
          href="/"
          className="transition hover:scale-[1.02]"
          aria-label="Fit Buddy home"
        >
          <FitBuddyLogo showTagline />
        </Link>

        <Link
          href="/"
          className="rounded-xl border border-white/15 bg-white/5 px-5 py-3 text-sm font-bold text-white transition hover:border-[#f97316]/60 hover:bg-[#f97316]/10 hover:text-[#ffcfad]"
        >
          Back home
        </Link>
      </header>

      <section className="relative z-10 mx-auto max-w-6xl px-6 pb-20 pt-8 lg:px-10">
        <div className="max-w-4xl">
          <p className="text-sm font-black uppercase tracking-[0.28em] text-[#d4ff00]">
            Privacy Policy
          </p>
          <h1 className="mt-5 text-5xl font-black leading-none tracking-[-0.04em] text-white md:text-7xl">
            Your data should train your plan, not leave your control.
          </h1>
          <p className="mt-7 max-w-3xl text-lg leading-8 text-[#c5c9ac]">
            This Privacy Policy explains how Fit Buddy collects and uses
            information to power your AI fitness companion experience across
            profile setup, workouts, nutrition, check-ins, wearable integrations,
            readiness insights, and coaching.
          </p>
          <p className="mt-5 text-sm font-semibold text-[#8f9378]">
            Last updated: June 28, 2026
          </p>
        </div>

        <div className="mt-12 grid gap-5">
          <section className="rounded-xl border border-[#d4ff00]/20 bg-[#121212]/80 p-6 shadow-[0_0_40px_rgba(212,255,0,0.06)] backdrop-blur-xl md:p-8">
            <div className="grid gap-6 md:grid-cols-[220px_1fr]">
              <div>
                <p className="text-xs font-black uppercase tracking-[0.24em] text-[#f97316]">
                  Snapshot
                </p>
                <h2 className="mt-3 text-2xl font-black text-white">
                  Plain-English summary
                </h2>
              </div>
              <div className="grid gap-4 text-base leading-7 text-[#d7dac6]">
                <p>
                  Fit Buddy uses your information to personalize your fitness
                  experience. This includes your profile, plans, logs, check-ins,
                  and wearable data if you choose to connect a provider.
                </p>
                <p>
                  Wearable data is used only for app features like dashboard
                  insights, workout guidance, diet recommendations, readiness
                  scores, and AI coaching. Fit Buddy does not sell your personal
                  data.
                </p>
              </div>
            </div>
          </section>

          {policySections.map((section) => (
            <section
              key={section.title}
              className="rounded-xl border border-white/10 bg-[#121212]/70 p-6 backdrop-blur-xl transition hover:border-[#f97316]/30 md:p-8"
            >
              <div className="grid gap-5 md:grid-cols-[220px_1fr]">
                <h2 className="text-2xl font-black tracking-tight text-white">
                  {section.title}
                </h2>
                <div className="grid gap-4 text-base leading-7 text-[#c5c9ac]">
                  {section.body.map((paragraph) => (
                    <p key={paragraph}>{paragraph}</p>
                  ))}
                </div>
              </div>
            </section>
          ))}
        </div>
      </section>
    </main>
  );
}
