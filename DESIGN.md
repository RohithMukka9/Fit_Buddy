# Design System: Fit Buddy

## 1. Visual Theme & Atmosphere

Fit Buddy is a premium dark product interface with an athletic, high-performance atmosphere. The surface should feel like a modern training console: focused, structured, powerful, and companion-like. Density is balanced for daily use, motion is restrained and state-driven, and the brand mark should carry the energy instead of every card competing for attention.

## 2. Color Palette & Roles

- **Training Black** (`#0A0A0A`) — primary app background.
- **Panel Charcoal** (`#121212`) — card and dashboard panel surfaces.
- **Rail Graphite** (`#151715`) — sidebar and persistent navigation surfaces.
- **Fit Lime** (`#CAF300`) — primary action, selected states, progress emphasis, and logo accent.
- **Athlete White** (`#F5F5F2`) — primary text and logo wordmark.
- **Recovery Gray** (`#C5C9AC`) — secondary text, descriptions, and inactive navigation labels.
- **Effort Orange** (`#F97316`) — workout intensity, calorie effort, warnings that are not errors.
- **Signal Blue** (`#3B82F6`) — informational metrics such as goal pacing or hydration.

Use Fit Lime sparingly. It should identify action, success, progress, and brand presence, not decorate every surface.

## 3. Typography Rules

- **Primary UI Font:** Geist — used for headings, labels, body, controls, and dashboard data.
- **Data Treatment:** Geist with tabular numbers where possible for metrics and charts.
- **Headings:** Heavy weight, tight but readable tracking, no letter spacing below `-0.04em`.
- **Labels:** Small, clear, often sentence case; uppercase only for compact dashboard metadata.
- **Body Text:** Relaxed line height, 65-75 character max for explanations.

Avoid display fonts inside controls, data rows, and dense dashboards.

## 4. Component Stylings

- **Logo:** A compact Fit Buddy mark combining an `F/B` monogram, forward motion, and companion signal. It must work as app icon, rail logo, and wordmark.
- **Buttons:** Rounded but controlled, tactile active state, strong text contrast, primary fill only for decisive actions.
- **Cards:** Dark glass-like panels with subtle borders, no nested card stacks. Use cards for metrics, repeated items, and framed tools only.
- **Inputs:** Label above input, dark filled field, clear focus border in Fit Lime, error text below.
- **Navigation:** Constant left rail on desktop, bottom rail on mobile. Icons and labels stay consistent across pages.
- **Charts:** Use Fit Lime for main progress, Effort Orange for workout/energy comparison, and muted grid lines.
- **Notifications:** Actionable feed items with icon, title, short body, and destination.

## 5. Layout Principles

Use a consistent app shell with a fixed rail and content constrained to readable dashboard widths. Top metric rows should be compact and scan-friendly. Larger chart and summary panels should align to a 12-column grid on desktop and collapse into one column on mobile. Preserve generous gutters so the dark UI feels premium instead of cramped.

## 6. Motion & Interaction

Use 150-250ms transitions for hover, focus, dropdowns, and button feedback. Motion should clarify state changes: menu open, save feedback, completion blur, progress update. Avoid decorative page-load animation. Respect reduced motion.

## 7. Anti-Patterns

No random gradients, no excessive neon, no cartoon mascot treatment, no broken image placeholders, no cramped labels inside tiny pills, no inconsistent sidebar names, no generic stock gym hero visual as the only brand signal, and no text overflow in metric tiles or buttons.
