import type { Metadata } from "next";
import LegalPage from "@/components/LegalPage";
import OuraDeletion from "@/components/OuraDeletion";
import { siteConfig } from "@/lib/site";

export const metadata: Metadata = {
  title: "Privacy Policy",
  description:
    "How Fit Buddy handles account, fitness, nutrition, and wearable data, including Oura Ring data.",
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
      "If you connect a wearable provider or health platform, Fit Buddy may collect data from providers such as WHOOP, Fitbit, Oura, or Health Connect.",
      "Wearable data may include sleep, recovery, HRV, resting heart rate, workouts, calories, steps, strain, body measurements, activity data, and similar health or fitness signals made available by the provider.",
      "You can use Fit Buddy without connecting a wearable integration, but some adaptive insights may not be available.",
    ],
  },
  {
    title: "Oura Ring",
    body: [
      "Connecting Oura is optional. In Profile, choose Connect Oura Ring to review permissions with Oura. You can choose which categories to share. When you select Sync Now, Fit Buddy requests up to 14 days of data for the categories you allow.",
      "Fit Buddy uses sleep duration, sleep score, Oura Readiness, heart rate variability during sleep, lowest sleeping heart rate, steps, calories burned, and active minutes to show your latest readings. It calculates daily heart rate averages using UTC dates. For workouts, it uses the activity type, start and end times, duration, and calories to show your latest workout.",
      "Fit Buddy processes Oura data for the current Profile view. It does not save Oura health records in your account, add them to your export, or use them for automatic workout completion, training guidance, nutrition suggestions, or AI coaching. Leaving the page or disconnecting clears the readings from view.",
    ],
  },
  {
    title: "How we use your data",
    body: [
      "Fit Buddy uses your information to personalize dashboard insights, workout plans, diet recommendations, readiness scores, progress analysis, and AI coaching.",
      "WHOOP and Fitbit data can help Fit Buddy adapt workout and nutrition guidance to your recovery, activity, and sleep patterns.",
      "We may use aggregated app behavior to improve reliability, safety, and product quality. This excludes Oura data.",
    ],
  },
  {
    title: "AI coaching",
    body: [
      "When you use AI Trainer, Fit Buddy may send your question, recent conversation, profile, workout and nutrition records, check-ins, and WHOOP or Fitbit summaries to a configured AI service such as Google Gemini or xAI. Fit Buddy excludes data retrieved through the Oura API from AI prompts and model training.",
      "Fit Buddy is not a medical provider. AI coaching is for fitness planning and general wellness support, not diagnosis, treatment, or emergency care.",
    ],
  },
  {
    title: "Sharing and selling data",
    body: [
      "Fit Buddy does not sell your personal data.",
      "Fit Buddy encrypts wearable access and refresh tokens before storing them on the server. We use them to access the data you authorize, renew access, and request revocation when supported.",
      "We may share data only when needed to operate the app, comply with law, protect safety, or use trusted infrastructure providers that help run Fit Buddy.",
    ],
  },
  {
    title: "Your controls",
    action: <OuraDeletion />,
    body: [
      "In Profile, open Wearable Integrations and select Disconnect to stop future syncs. For Oura, Fit Buddy removes the stored tokens and asks Oura to revoke access. If revocation fails, Fit Buddy displays a message asking you to revoke access through Oura.",
      "Disconnecting WHOOP or Fitbit keeps previously synced history. Select Export data in Profile to download your Fit Buddy information, including recent WHOOP and Fitbit records.",
      "You can withdraw Oura permissions at any time. To remove your Oura connection and related data, select Disconnect in Profile or use the form below. The form sends a one-time code to your Fit Buddy account email. The code expires after 15 minutes. Fit Buddy removes the connection when you confirm deletion.",
      "For help with Oura deletion, contact us at the email below. We will complete Oura data deletion requests within 72 hours.",
      "You can request deletion of your account data, fitness profile, workout data, diet data, wearable data, and related records by contacting us.",
      "For other Fit Buddy records, some information may be retained temporarily when required for security, legal compliance, backup recovery, or abuse prevention.",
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
    <LegalPage
      title="Privacy Policy"
      introduction="This Privacy Policy explains how Fit Buddy collects and uses your profile, workout, nutrition, check-in, wearable, and coaching data."
      updated="December 28, 2026"
      sections={policySections}
      relatedPage={{ href: "/terms", label: "Terms of Service" }}
    />
  );
}
