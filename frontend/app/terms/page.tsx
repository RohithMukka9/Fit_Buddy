import type { Metadata } from "next";
import LegalPage from "@/components/LegalPage";
import { siteConfig } from "@/lib/site";

export const metadata: Metadata = {
  title: "Terms of Service",
  description: "The terms for using Fit Buddy’s fitness planning, AI coaching, and wearable integrations.",
  alternates: { canonical: "/terms" },
  openGraph: {
    title: "Terms of Service | Fit Buddy",
    description: "How to use Fit Buddy, manage your account, and connect a wearable.",
    url: `${siteConfig.url}/terms`,
  },
};

const terms = [
  {
    title: "Using Fit Buddy",
    body: [
      "These terms govern your use of Fit Buddy. By creating an account or using the service, you agree to these terms.",
      "Fit Buddy helps you plan workouts and meals, track progress, and ask questions about your training. You can use the app without connecting a wearable.",
    ],
  },
  {
    title: "Your account",
    body: [
      "Provide accurate information and keep your profile up to date. Changes to your goals, injuries, allergies, or activity level can affect the guidance you receive.",
      "Keep your sign-in details private. If you suspect someone has accessed your account, change your password and contact us.",
      "Use only accounts and wearable data you have permission to access. Do not attempt to access another person’s records, bypass access controls, or interfere with the service.",
    ],
  },
  {
    title: "Fitness and nutrition guidance",
    body: [
      "Fit Buddy provides general fitness and wellness information. The app and its AI Trainer do not provide medical advice, diagnosis, treatment, or emergency care.",
      "Plans, calorie estimates, and AI responses can be incomplete or inaccurate. Check exercise instructions, ingredients, and serving sizes before following a suggestion. Seek qualified advice about injuries, allergies, or medical conditions that affect your training or diet.",
      "Stop an exercise if it causes pain or makes you feel unwell. For an emergency, contact your local emergency services.",
    ],
  },
  {
    title: "Connected wearables",
    body: [
      "You choose whether to connect WHOOP, Fitbit through Google Health, or Oura. Each provider controls its own account, permissions, and data availability. Its terms also apply when you use its services.",
      "Wearable data can arrive late or contain gaps. Fit Buddy may automatically mark a planned session complete when a synced WHOOP or Fitbit workout matches it. Check your workout history for accuracy.",
      "Oura readings are available in Profile for the current view only. Fit Buddy excludes Oura data from saved history, AI coaching, and automatic workout completion. Oura Readiness and WHOOP Recovery use different measures.",
      "To stop future syncs, open Profile, find Wearable Integrations, and select Disconnect. See the Privacy Policy for export and deletion options.",
    ],
  },
  {
    title: "Your information",
    body: [
      "You keep your rights to the information you submit. You allow Fit Buddy to use that information to provide the features you choose, as described in the Privacy Policy.",
      "Fit Buddy and its licensors retain their rights to the app, its design, and its software. Connected providers retain their rights to their services, trademarks, and scoring methods.",
    ],
  },
  {
    title: "Availability and warranties",
    body: [
      "Fit Buddy and connected services may be interrupted or change over time. We cannot guarantee continuous availability, accurate measurements, or specific fitness results.",
      "To the extent permitted by law, Fit Buddy is provided as available. On behalf of third-party service providers, we disclaim all express and implied warranties, including merchantability, fitness for a particular purpose, and non-infringement.",
      "To the extent permitted by law, third-party service providers are not liable for indirect, consequential, special, or punitive damages arising from your use of Fit Buddy or a connected service. These terms do not limit rights that applicable law protects.",
    ],
  },
  {
    title: "Ending use and changes",
    body: [
      "You can stop using Fit Buddy at any time. To request deletion of your account or data, contact us. We may restrict access to protect users or the service if these terms are violated.",
      "We may revise these terms when the service changes. The date at the top of this page shows when we last revised them.",
    ],
  },
  {
    title: "Contact",
    body: ["For questions about these terms, email krishnarohithmukka09@gmail.com."],
  },
];

export default function TermsPage() {
  return (
    <LegalPage
      title="Terms of Service"
      introduction="These terms explain how to use Fit Buddy, what to expect from its guidance, and how connected services work."
      updated="December 28, 2026"
      sections={terms}
      relatedPage={{ href: "/privacy", label: "Privacy Policy" }}
    />
  );
}
