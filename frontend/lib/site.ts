export const siteConfig = {
  name: "Fit Buddy",
  tagline: "Your AI Fitness Companion",
  description:
    "Fit Buddy is an AI fitness companion for personalized workouts, meal plans, check-ins, progress tracking, and coaching.",
  url:
    process.env.NEXT_PUBLIC_SITE_URL?.replace(/\/+$/, "") ||
    "https://fit-buddy-theta.vercel.app",
  locale: "en_US",
  keywords: [
    "AI fitness companion",
    "AI personal trainer",
    "fitness tracker",
    "workout planner",
    "meal planner",
    "nutrition tracker",
    "Fit Buddy",
  ],
};
