from typing import List
from sqlalchemy.orm import Session
from app import models


def generate_rule_based_recommendations(profile, latest_checkin, db: Session) -> List[str]:
    """Generate up to 5 rule-based recommendations using seeded AI tables and
    check-in/profile context. Safely returns a short list of strings.

    - If latest_checkin is None, returns a single starter-plan recommendation.
    - Uses simple numeric thresholds and injury alternatives.
    - Matches ai_rules.condition keywords against a flattened context string.
    """
    try:
        if not latest_checkin:
            return [
                "No weekly check-in found yet. Follow the starter plan for one week, then submit your first check-in."
            ]

        recs = []
        seen = set()

        # Helper to add unique recs
        def add_rec(text):
            if not text:
                return
            t = text.strip()
            if not t:
                return
            key = t.lower()
            if key in seen:
                return
            seen.add(key)
            recs.append(t)

        # Basic threshold rules
        try:
            workout_completion = int(getattr(latest_checkin, 'workout_completion', 0) or 0)
        except Exception:
            workout_completion = 0

        try:
            diet_adherence = int(getattr(latest_checkin, 'diet_adherence', 0) or 0)
        except Exception:
            diet_adherence = 0

        try:
            sleep_hours = float(getattr(latest_checkin, 'sleep_hours', 0) or 0)
        except Exception:
            sleep_hours = 0.0

        try:
            energy_level = int(getattr(latest_checkin, 'energy_level', 0) or 0)
        except Exception:
            energy_level = 0

        if workout_completion < 70:
            add_rec(
                "Workout consistency is below 70%. Focus on improving consistency; consider reducing workout volume or frequency this week to prioritise adherence."
            )

        if diet_adherence < 70:
            add_rec(
                "Diet adherence is below 70%. Simplify meals this week and focus on consistent, easy-to-follow nutrition choices."
            )

        if sleep_hours < 6:
            add_rec(
                "Sleep is low (<6 hours). Prioritise recovery and aim for earlier bedtimes or naps this week."
            )

        if energy_level < 5:
            add_rec(
                "Energy levels are low. Consider lighter training sessions, active recovery or a deload week."
            )

        # Injuries: profile.injuries is a nullable string; support comma-separated values
        injuries_raw = getattr(profile, 'injuries', None) or ''
        injuries = [i.strip() for i in injuries_raw.split(',') if i.strip()]

        if injuries:
            for inj in injuries:
                # query InjuryAlternative where injury_type matches partially (case-insensitive)
                rows = db.query(models.InjuryAlternative).filter(
                    models.InjuryAlternative.injury_type.ilike(f"%{inj}%")
                ).all()

                for r in rows:
                    text = None
                    if getattr(r, 'recommended_alternative', None):
                        text = f"For {inj}: {r.recommended_alternative}. {r.safety_note or ''}".strip()
                    elif getattr(r, 'safety_note', None):
                        text = f"For {inj}: {r.safety_note}"

                    add_rec(text)

        # Use AI rules table as extra recommendations
        # Flatten context: profile fields + latest_checkin notes and numeric flags
        context_parts = [
            str(getattr(profile, 'goal', '') or ''),
            str(getattr(profile, 'experience_level', '') or ''),
            str(getattr(profile, 'diet_preference', '') or ''),
            injuries_raw,
            str(getattr(latest_checkin, 'notes', '') or ''),
            f"sleep:{sleep_hours}",
            f"energy:{energy_level}",
            f"workout_completion:{workout_completion}",
            f"diet_adherence:{diet_adherence}",
        ]

        context = " ".join([p.lower() for p in context_parts if p])

        ai_rules = db.query(models.AIRule).order_by(models.AIRule.priority).all()

        for rule in ai_rules:
            cond = (rule.condition or '').lower()
            # very simple keyword matching: check if any word from condition appears in context
            if not cond:
                continue

            # split condition into tokens and check presence
            tokens = [t.strip() for t in cond.replace(',', ' ').split() if t.strip()]
            if any(tok in context for tok in tokens):
                add_rec(rule.recommendation)

            if len(recs) >= 5:
                break

        # Ensure limit to 5
        return recs[:5] if recs else ["No specific recommendations. Continue current plan and report any issues next check-in."]

    except Exception:
        # Safe fallback
        return [
            "Could not generate recommendations at this time. Please try again later or follow your current trainer plan."
        ]
