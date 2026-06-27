import { siteConfig } from "@/lib/site";

export const dynamic = "force-static";

export function GET() {
  const content = `# ${siteConfig.name}

> ${siteConfig.tagline}

${siteConfig.description}

## Primary audience

Fit Buddy is built for people who want a personalized digital fitness companion for workouts, nutrition, check-ins, progress tracking, and AI coaching.

## Core capabilities

- Personalized workout plans based on goal, level, preferred location, and workout days per week.
- Meal planning and nutrition tracking for calories, protein, carbohydrates, fats, and water intake.
- Daily check-ins for weight, sleep, energy, workout adherence, diet adherence, and notes.
- AI Trainer chat that uses the user's profile, workouts, diet logs, and check-ins for contextual coaching.
- Profile management for fitness goal, experience level, diet preference, body metrics, and workout schedule.

## Public pages

- Homepage: ${siteConfig.url}/

## Private application pages

Dashboard, workouts, diet, check-in, AI Trainer, and profile pages require user context and should not be indexed as public web content.

## Brand facts

- Product name: Fit Buddy
- Tagline: ${siteConfig.tagline}
- Category: AI fitness companion, fitness planning, workout tracking, nutrition tracking
- Tone: premium, practical, supportive, sporty
`;

  return new Response(content, {
    headers: {
      "Content-Type": "text/plain; charset=utf-8",
      "Cache-Control": "public, max-age=3600, s-maxage=86400",
    },
  });
}
