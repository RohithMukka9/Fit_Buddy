import os
from pathlib import Path
import requests
from typing import List
from datetime import date, timedelta
from sqlalchemy import or_
from dotenv import load_dotenv
from app.services.rule_engine import generate_rule_based_recommendations
from app.services.fitness_calculator import (
    calculate_bmi,
    calculate_bmr,
    calculate_tdee,
    calculate_goal_calories,
)
from app.services.workout_generator import generate_workout_plan
from app.services.diet_generator import generate_diet_plan
from app.services.progress_analytics import generate_progress_analytics
from app.services.wearable_service import active_provider
from app import models


load_dotenv(Path(__file__).resolve().parents[2] / ".env")


def _env_int(name, default):
    try:
        return int(os.getenv(name, default))
    except (TypeError, ValueError):
        return default


XAI_API_BASE_URL = os.getenv("XAI_API_BASE_URL", "https://api.x.ai/v1").rstrip("/")
XAI_CHAT_COMPLETIONS_URL = f"{XAI_API_BASE_URL}/chat/completions"
XAI_MODEL = os.getenv("XAI_MODEL", "grok-4.3")
GEMINI_API_MODE = os.getenv("GEMINI_API_MODE", "generate_content").strip().lower()
GEMINI_GENERATE_URL_TEMPLATE = os.getenv(
    "GEMINI_GENERATE_URL_TEMPLATE",
    "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
)
GEMINI_INTERACTIONS_URL = os.getenv(
    "GEMINI_INTERACTIONS_URL",
    "https://generativelanguage.googleapis.com/v1beta/interactions",
)
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
AI_PRIMARY_PROVIDER = os.getenv("AI_PRIMARY_PROVIDER", "xai").strip().lower()
AI_PROVIDER_TIMEOUT_SECONDS = _env_int("AI_PROVIDER_TIMEOUT_SECONDS", 25)



def generate_fallback_response(
    question: str,
    profile,
    checkins,
    chat_history=None,
    app_summary=None,
):
    latest = _latest_checkin(checkins)

    response = []
    app_summary = app_summary or {}
    targets = app_summary.get("targets", {})
    today_totals = app_summary.get("today_nutrition_totals", {})
    today_workout = app_summary.get("today_workout_summary", {})
    analytics = app_summary.get("analytics", {})

    # Safe handling for invalid or placeholder goals
    goal = getattr(profile, 'goal', None)
    if not goal or str(goal).strip().lower() in ("string", "test"):
        response.append("Your goal is not clearly set yet.")
    else:
        response.append(f"Your current goal is {str(goal).replace('_', ' ')}.")

    if latest:
        response.append(
            f"Your latest weight is {latest.current_weight} kg, "
            f"workout adherence is {latest.workout_adherence}%, "
            f"diet adherence is {latest.diet_adherence}%, "
            f"and sleep is {latest.sleep_hours} hours."
        )

    if targets:
        response.append(
            f"Your current daily targets are {targets.get('goal_calories', 0)} kcal, "
            f"{targets.get('protein_g', 0)}g protein, {targets.get('carbs_g', 0)}g carbs, "
            f"{targets.get('fats_g', 0)}g fats, and {targets.get('water_liters', 0)}L water."
        )

    if today_totals:
        response.append(
            f"Today you have logged {today_totals.get('calories', 0)} kcal, "
            f"{today_totals.get('protein_g', 0)}g protein, and {today_totals.get('water_liters', 0)}L water."
        )

    if today_workout:
        response.append(
            f"Today's workout log shows {today_workout.get('completed_exercises', 0)} of "
            f"{today_workout.get('planned_exercises', 0)} planned exercises checked "
            f"across {today_workout.get('sessions', 0)} session(s)."
        )

    if analytics:
        response.append(
            f"Your current streak is {analytics.get('current_streak', 0)} days and goal progress is {analytics.get('goal_progress_percent', 0)}%."
        )

    question = question.lower()

    # Specialized fallbacks for pain/fatigue mentions
    if 'knee' in question and 'pain' in question:
        return _pain_fallback('knee')
    if 'shoulder' in question and 'pain' in question:
        return _pain_fallback('shoulder')
    if ('back' in question or 'lower back' in question) and 'pain' in question:
        return _pain_fallback('back')
    if 'tired' in question or 'fatigue' in question or 'tire' in question:
        return _pain_fallback('fatigue')

    asks_workout = "workout" in question or "exercise" in question or "training" in question
    asks_diet = "diet" in question or "eat" in question or "meal" in question or "nutrition" in question

    if asks_workout and asks_diet:
        completed = _safe_number(today_workout.get("completed_exercises", 0))
        planned = _safe_number(today_workout.get("planned_exercises", 0))
        if planned > 0 and completed >= planned:
            response.append(
                "Your workout is complete for today, so focus on recovery, hydration, and keeping the next meal close to your remaining calorie and macro targets."
            )
        else:
            response.append(
                "For today, finish only the unchecked exercises you can do with good form, then keep your next meal close to the remaining calorie and macro targets."
            )
    elif "weight" in question or "lose" in question:
        response.append(
            "For weight loss, focus on a steady calorie deficit, high protein intake, regular training, and good sleep."
        )
    elif asks_diet:
        response.append(
            "For diet, prioritize protein, stay close to your calorie target, and keep meals simple and repeatable."
        )
    elif asks_workout:
        response.append(
            "For workouts, focus on consistency, proper form, progressive overload, and recovery."
        )
    else:
        response.append(
            "Keep following your current plan and submit weekly check-ins so I can guide you better."
        )

    return " ".join(response)


def _pain_fallback(kind: str):
    if kind == 'knee':
        return (
            "Since you mentioned knee pain, avoid painful lower-body movements for now and switch to knee-friendly options like glute bridges, hip hinges, step-ups only if pain-free, or low-impact cardio. "
            "Keep intensity lighter for a few sessions and focus on form. If the pain is sharp, swelling, worsening, or continues, check with a healthcare professional."
        )
    if kind == 'shoulder':
        return (
            "For shoulder pain, avoid overhead pressing and heavy loading of the shoulder; prioritize pain-free movements, scapular stability work, and gentle mobility. "
            "Reduce load and volume, focus on form, and see a healthcare professional if pain is sharp or worsening."
        )
    if kind == 'back':
        return (
            "For back pain, avoid forward flexion under load and heavy spinal loading; do hinge-based, core-supportive movements like hip hinges and glute bridges. "
            "Keep intensity conservative and consult a professional if pain is severe, radiating, or limits daily activities."
        )
    if kind == 'fatigue':
        return (
            "You mentioned feeling tired — prioritize recovery: reduce intensity for a few sessions, improve sleep and nutrition, and consider a deload or active recovery day. "
            "If fatigue persists despite rest, check underlying causes with a professional."
        )
    return ""


def _today_iso():
    return date.today().isoformat()


def _safe_number(value, default=0):
    try:
        return float(value or default)
    except (TypeError, ValueError):
        return float(default)


def _round(value, digits=1):
    return round(_safe_number(value), digits)


def _percent(current, target):
    target = _safe_number(target)
    if target <= 0:
        return 0
    return max(0, min(100, round((_safe_number(current) / target) * 100)))


def _macro_adherence(current, target):
    target = _safe_number(target)
    if target <= 0:
        return 0

    score = 100 - (abs(_safe_number(current) - target) / target) * 100
    return max(0, min(100, round(score)))


def _checkin_sort_key(checkin):
    checkin_date = getattr(checkin, "checkin_date", "") or ""
    return (str(checkin_date), getattr(checkin, "id", 0) or 0)


def _latest_checkin(checkins):
    if not checkins:
        return None
    return sorted(checkins, key=_checkin_sort_key)[-1]


def _water_target_liters(weight_kg):
    return round(max(_safe_number(weight_kg) * 0.035, 2.0), 1)


def _sum_nutrition_logs(logs):
    return {
        "calories": round(sum(_safe_number(item.calories) for item in logs), 1),
        "protein_g": round(sum(_safe_number(item.protein_g) for item in logs), 1),
        "carbs_g": round(sum(_safe_number(item.carbs_g) for item in logs), 1),
        "fats_g": round(sum(_safe_number(item.fats_g) for item in logs), 1),
        "water_liters": round(sum(_safe_number(item.water_liters) for item in logs), 2),
    }


def _build_targets(profile, db):
    bmr = calculate_bmr(
        profile.weight_kg,
        profile.height_cm,
        profile.age,
        profile.gender,
    )
    tdee = calculate_tdee(bmr, profile.activity_level)
    goal_calories = calculate_goal_calories(tdee, profile.goal)
    diet_plan = generate_diet_plan(
        profile.weight_kg,
        profile.goal,
        goal_calories,
        profile.diet_preference,
        profile.gender,
        profile.experience_level,
        db,
    )
    macros = diet_plan.get("macros", {})

    return {
        "bmi": calculate_bmi(profile.weight_kg, profile.height_cm),
        "bmr": bmr,
        "tdee": tdee,
        "goal_calories": goal_calories,
        "protein_g": macros.get("protein_g", 0),
        "carbs_g": macros.get("carbs_g", 0),
        "fats_g": macros.get("fats_g", 0),
        "water_liters": _water_target_liters(profile.weight_kg),
        "diet_plan": diet_plan,
    }


def _diet_score(totals, targets):
    scores = [
        _macro_adherence(totals["calories"], targets["goal_calories"]),
        _macro_adherence(totals["protein_g"], targets["protein_g"]),
        _macro_adherence(totals["carbs_g"], targets["carbs_g"]),
        _macro_adherence(totals["fats_g"], targets["fats_g"]),
    ]
    return round(sum(scores) / len(scores)) if scores else 0


def _summarize_workout_plan(profile, db):
    lines = ["Current Workout Plans:"]

    for location in ["Gym", "Home"]:
        plan = generate_workout_plan(
            profile.goal,
            profile.experience_level,
            profile.workout_days,
            db,
            location,
        )
        schedule = plan.get("weekly_schedule", [])
        lines.append(
            f"- {location}: {plan.get('plan_name', 'Workout plan')} with {len(schedule)} planned days."
        )

        for day in schedule[:6]:
            exercise_names = [
                exercise.get("name", "Exercise")
                for exercise in day.get("exercises", [])[:4]
            ]
            suffix = ", ".join(exercise_names)
            if len(day.get("exercises", [])) > 4:
                suffix += ", ..."
            lines.append(
                f"  - {day.get('day')}: {day.get('type')} ({day.get('duration_min')} min), exercises: {suffix or 'none'}"
            )

    return "\n".join(lines)


def _summarize_workout_sessions(profile, db):
    sessions = db.query(models.WorkoutSession).filter(
        models.WorkoutSession.profile_id == profile.id
    ).order_by(
        models.WorkoutSession.id.desc()
    ).limit(12).all()

    if not sessions:
        return "Workout Logs: No workout sessions logged yet."

    lines = ["Recent Workout Logs:"]
    for session in sessions:
        logs = db.query(models.ExerciseLog).filter(
            models.ExerciseLog.session_id == session.id
        ).all()
        completed = sum(1 for log in logs if int(log.completed or 0) == 1)
        total = len(logs)
        sample = [
            f"{log.exercise_name} ({'done' if int(log.completed or 0) == 1 else 'not done'}, {log.actual_sets or log.sets or 0} sets x {log.actual_reps or log.reps or '-'})"
            for log in logs[:5]
        ]
        lines.append(
            f"- {session.workout_date or 'unknown date'} {session.workout_day} {session.location}: {completed}/{total} exercises checked, status {session.status}. Exercises: {'; '.join(sample) or 'none'}"
        )

    return "\n".join(lines)


def _summarize_readiness(profile, db):
    if not active_provider(db, profile.id):
        return "Wearable Readiness: Connect and sync a wearable for adaptive training guidance."
    readiness = db.query(models.ReadinessScore).filter(
        models.ReadinessScore.user_id == profile.id,
    ).order_by(
        models.ReadinessScore.date.desc(),
        models.ReadinessScore.id.desc(),
    ).first()

    if not readiness:
        return (
            "Wearable Readiness: No readiness score is available yet. "
            "Ask the user to sync WHOOP or Fitbit if they want adaptive training guidance."
        )

    return "\n".join([
        "Fit Buddy Readiness:",
        f"- Date: {readiness.date}",
        f"- Status: {readiness.readiness_status}",
        f"- Score: {readiness.readiness_score}",
        f"- Reason: {readiness.main_reason}",
        f"- Workout adjustment: {readiness.workout_adjustment}",
        f"- Diet adjustment: {readiness.diet_adjustment}",
    ])


def _summarize_wearable_habits(profile, db):
    provider = active_provider(db, profile.id)
    if not provider:
        return "Wearable Habit Signals: No synced wearable metrics yet."
    recent_metrics = db.query(models.WearableDailyMetric).filter(
        models.WearableDailyMetric.user_id == profile.id,
        models.WearableDailyMetric.provider == provider,
    ).order_by(
        models.WearableDailyMetric.date.desc(),
        models.WearableDailyMetric.id.desc(),
    ).limit(7).all()

    if not recent_metrics:
        return "Wearable Habit Signals: No synced wearable metrics yet."

    metric = recent_metrics[0]

    lines = [
        "Wearable Habit Signals:",
        f"- Provider/date: {metric.provider} / {metric.date}",
        f"- Sleep minutes: {metric.sleep_minutes}",
        f"- Steps: {metric.steps}",
        f"- Active minutes: {metric.active_minutes}",
        f"- Calories burned: {metric.calories_burned}",
        f"- Resting HR: {metric.resting_hr}",
        f"- HRV: {metric.hrv}",
    ]

    if metric.sleep_minutes is not None and metric.sleep_minutes < 420:
        lines.append("- Coaching priority: protect sleep and reduce training aggression.")
    if metric.steps is not None and metric.steps < 6000:
        lines.append("- Coaching priority: suggest easy walking before cutting calories further.")
    if metric.active_minutes is not None and metric.active_minutes >= 45:
        lines.append("- Coaching priority: support activity with hydration, protein, and carbs around training.")

    averages = []
    for field, label, suffix in [
        ("sleep_minutes", "sleep", " min"),
        ("steps", "steps", ""),
        ("active_minutes", "active minutes", " min"),
        ("calories_burned", "calories burned", " kcal"),
        ("recovery_score", "recovery", "%"),
        ("hrv", "HRV", ""),
        ("resting_hr", "resting HR", " bpm"),
    ]:
        values = [
            float(getattr(item, field))
            for item in recent_metrics
            if getattr(item, field) is not None
        ]
        if values:
            averages.append(f"{label}: {round(sum(values) / len(values), 1)}{suffix}")

    if averages:
        lines.append(f"- Recent wearable averages ({len(recent_metrics)} synced days): " + "; ".join(averages) + ".")

    return "\n".join(lines)


def _workout_summary_for_date(profile, db, workout_date):
    sessions = db.query(models.WorkoutSession).filter(
        models.WorkoutSession.profile_id == profile.id,
        models.WorkoutSession.workout_date == workout_date,
    ).all()

    logs = []
    for session in sessions:
        logs.extend(
            db.query(models.ExerciseLog).filter(
                models.ExerciseLog.session_id == session.id
            ).all()
        )

    completed = sum(1 for log in logs if int(log.completed or 0) == 1)
    total = len(logs)

    return {
        "sessions": len(sessions),
        "completed_exercises": completed,
        "planned_exercises": total,
        "percent": _percent(completed, total),
    }


def _summarize_nutrition(profile, db, targets):
    today = _today_iso()
    start_date = date.today() - timedelta(days=6)
    logs = db.query(models.NutritionLog).filter(
        models.NutritionLog.profile_id == profile.id,
        models.NutritionLog.log_date >= start_date.isoformat(),
    ).all()

    today_logs = [
        log for log in logs
        if str(log.log_date) == today
    ]
    today_totals = _sum_nutrition_logs(today_logs)
    today_score = _diet_score(today_totals, targets) if today_logs else 0

    lines = [
        "Nutrition Targets:",
        f"- Calories: {targets['goal_calories']} kcal/day, protein: {targets['protein_g']} g, carbs: {targets['carbs_g']} g, fats: {targets['fats_g']} g, water: {targets['water_liters']} L.",
        "Today's Nutrition Logs:",
        f"- Logged {today_totals['calories']} kcal ({_percent(today_totals['calories'], targets['goal_calories'])}%), protein {today_totals['protein_g']} g ({_percent(today_totals['protein_g'], targets['protein_g'])}%), carbs {today_totals['carbs_g']} g ({_percent(today_totals['carbs_g'], targets['carbs_g'])}%), fats {today_totals['fats_g']} g ({_percent(today_totals['fats_g'], targets['fats_g'])}%), water {today_totals['water_liters']} L ({_percent(today_totals['water_liters'], targets['water_liters'])}%). Diet adherence score today: {today_score}%.",
    ]

    if today_logs:
        for log in today_logs[:8]:
            lines.append(
                f"  - {log.meal_type or 'meal'}: {log.meal_name or 'Logged item'}, status {log.status}, {log.calories} kcal, P{log.protein_g}/C{log.carbs_g}/F{log.fats_g}, water {log.water_liters} L."
            )
    else:
        lines.append("  - No meals or water logged today yet.")

    by_date = {}
    for log in logs:
        by_date.setdefault(str(log.log_date), []).append(log)

    if by_date:
        lines.append("Recent Nutrition Trend:")
        for log_date in sorted(by_date)[-7:]:
            totals = _sum_nutrition_logs(by_date[log_date])
            lines.append(
                f"- {log_date}: {totals['calories']} kcal, P{totals['protein_g']}/C{totals['carbs_g']}/F{totals['fats_g']}, water {totals['water_liters']} L, score {_diet_score(totals, targets)}%."
            )

    return "\n".join(lines), today_score, today_totals


def _summarize_checkins(profile, checkins):
    if not checkins:
        return "Check-Ins: No progress check-ins submitted yet.", {}

    sorted_checkins = sorted(checkins, key=_checkin_sort_key)
    analytics = generate_progress_analytics(profile, list(reversed(sorted_checkins)))
    lines = [
        "Progress Check-Ins:",
        f"- Current streak: {analytics.get('current_streak', 0)} days. Weight change: {analytics.get('weight_change_kg', 0)} kg. Goal progress: {analytics.get('goal_progress_percent', 0)}%. Avg sleep: {analytics.get('average_sleep', 0)} h. Avg energy: {analytics.get('average_energy', 0)}.",
    ]

    for checkin in sorted_checkins[-6:]:
        lines.append(
            f"- {getattr(checkin, 'checkin_date', None) or 'unknown date'}: weight {checkin.current_weight} kg, sleep {checkin.sleep_hours} h, energy {checkin.energy_level}, workout adherence {checkin.workout_adherence}%, diet adherence {checkin.diet_adherence}%, notes: {checkin.notes or 'none'}."
        )

    return "\n".join(lines), analytics


def build_live_app_context(profile, checkins, db):
    targets = _build_targets(profile, db)
    nutrition_context, today_diet_score, today_nutrition_totals = _summarize_nutrition(
        profile,
        db,
        targets,
    )
    checkin_context, analytics = _summarize_checkins(profile, checkins)

    context = f"""
Live App Context:
Current Profile:
- ID: {profile.id}
- Name: {profile.name}
- Age/Gender: {profile.age}, {profile.gender}
- Height/Weight: {profile.height_cm} cm, {profile.weight_kg} kg
- Goal: {profile.goal}
- Activity Level: {profile.activity_level}
- Experience Level: {profile.experience_level}
- Diet Preference: {profile.diet_preference}
- Injuries/Allergies: {profile.injuries or 'none'}
- Workout Days Per Week: {profile.workout_days}

Fitness Metrics:
- BMI: {targets['bmi']}
- BMR: {targets['bmr']} kcal/day
- TDEE: {targets['tdee']} kcal/day
- Goal Calories: {targets['goal_calories']} kcal/day

{_summarize_workout_plan(profile, db)}

{_summarize_workout_sessions(profile, db)}

{_summarize_readiness(profile, db)}

{_summarize_wearable_habits(profile, db)}

{nutrition_context}

{checkin_context}
"""

    summary = {
        "targets": targets,
        "today_diet_score": today_diet_score,
        "today_nutrition_totals": today_nutrition_totals,
        "today_workout_summary": _workout_summary_for_date(
            profile,
            db,
            _today_iso(),
        ),
        "analytics": analytics,
    }

    return context.strip(), summary


def _clean_model_response(text):
    if not text:
        return text

    return (
        text
        .replace("Virtual Gym Trainer", "Fit Buddy")
        .replace("virtual gym trainer", "Fit Buddy")
        .replace("starter plan", "current workout plan")
        .replace("Starter plan", "Current workout plan")
    )


def _ground_model_response(text, profile, app_summary):
    text = _clean_model_response(text or "")
    app_summary = app_summary or {}
    targets = app_summary.get("targets", {})
    totals = app_summary.get("today_nutrition_totals", {})
    workout = app_summary.get("today_workout_summary", {})
    analytics = app_summary.get("analytics", {})

    if not targets:
        return text

    fact_line = (
        f"Using your latest Fit Buddy data: your goal is {profile.goal}, "
        f"level is {profile.experience_level}, plan is {profile.workout_days} workout days/week, "
        f"BMI is {targets.get('bmi', 0)}, daily target is {targets.get('goal_calories', 0)} kcal, "
        f"and today you have logged {totals.get('calories', 0)} kcal, "
        f"{totals.get('protein_g', 0)}g protein, and {totals.get('water_liters', 0)}L water. "
        f"Workout today: {workout.get('completed_exercises', 0)}/{workout.get('planned_exercises', 0)} exercises checked. "
        f"Current streak: {analytics.get('current_streak', 0)} days."
    )

    important_values = [
        str(profile.goal),
        str(targets.get("goal_calories", "")),
        str(totals.get("calories", "")),
        str(analytics.get("current_streak", "")),
    ]

    if any(value and value in text for value in important_values):
        return text

    return f"{fact_line} {text}".strip()


def build_user_context(profile, checkins):
    latest = _latest_checkin(checkins)

    # sanitize goal display
    goal_val = getattr(profile, 'goal', None)
    if not goal_val or str(goal_val).strip().lower() in ("string", "test"):
        goal_text = "not clearly set yet"
    else:
        goal_text = str(goal_val).replace('_', ' ')

    user_context = f"""
User Profile:
Name: {profile.name}
Goal: {goal_text}
Starting Weight: {profile.weight_kg} kg
Activity Level: {profile.activity_level}
Diet Preference: {profile.diet_preference}
Experience Level: {profile.experience_level}
Workout Days Per Week: {profile.workout_days}
"""

    progress_context = "Progress Data: No check-ins submitted yet."

    if latest:
        progress_context = f"""
Latest Check-In:
Current Weight: {latest.current_weight} kg
Sleep Hours: {latest.sleep_hours}
Energy Level: {latest.energy_level}
Workout Adherence: {latest.workout_adherence}%
Diet Adherence: {latest.diet_adherence}%
Notes: {latest.notes}
"""

    return user_context, progress_context


def build_ai_context(profile, latest_checkin, db) -> tuple:
    """Build adaptive recommendations, injury alternatives, and exercise substitutions
    to include in the AI prompt. Returns (context_string, injuries_list, subs_list).
    """
    adaptive = []
    injuries_list = []
    subs_list = []

    try:
        if latest_checkin is None:
            adaptive = [
                "No progress check-in has been submitted yet. Use the user's workout logs, nutrition logs, and current plan for today's guidance, and remind them to submit a check-in."
            ]
        else:
            adaptive = generate_rule_based_recommendations(profile, latest_checkin, db) or []
    except Exception:
        adaptive = []

    # Injuries
    injuries_raw = getattr(profile, 'injuries', '') or ''
    injuries = [i.strip() for i in injuries_raw.split(',') if i.strip()]
    if injuries:
        for inj in injuries:
            rows = db.query(models.InjuryAlternative).filter(
                models.InjuryAlternative.injury_type.ilike(f"%{inj}%")
            ).limit(5).all()

            for r in rows:
                text = None
                if getattr(r, 'recommended_alternative', None):
                    text = f"{r.recommended_alternative}. {r.safety_note or ''}".strip()
                elif getattr(r, 'safety_note', None):
                    text = r.safety_note

                if text:
                    injuries_list.append(f"For {inj}: {text}")

    # Exercise substitutions: include simple list of original -> substitute
    try:
        subs = db.query(models.ExerciseSubstitution).limit(10).all()
        for s in subs:
            left = getattr(s, 'original_exercise', None)
            right = getattr(s, 'substitute_exercise', None)
            if left and right:
                subs_list.append(f"{left} -> {right}")
    except Exception:
        subs_list = []

    # Build short context string
    parts = []
    if adaptive:
        parts.append("Adaptive Recommendations:")
        for a in adaptive:
            parts.append(f"- {a}")

    if injuries_list:
        parts.append("Injury Safe Alternatives:")
        for it in injuries_list:
            parts.append(f"- {it}")

    if subs_list:
        parts.append("Exercise Substitutions:")
        for st in subs_list:
            parts.append(f"- {st}")

    context_string = "\n".join(parts)

    return context_string, injuries_list, subs_list


def _provider_order():
    if AI_PRIMARY_PROVIDER == "gemini":
        return ["gemini", "xai"]
    return ["xai", "gemini"]


def _extract_xai_text(data):
    choices = data.get("choices") or []
    if not choices:
        return ""

    message = choices[0].get("message") or {}
    content = message.get("content")

    if isinstance(content, str):
        return content

    if isinstance(content, list):
        return " ".join(
            item.get("text", "")
            for item in content
            if isinstance(item, dict)
        ).strip()

    return ""


def _extract_gemini_text(data):
    output_text = data.get("output_text")
    if output_text:
        return output_text

    outputs = data.get("outputs") or []
    text_parts = []
    for output in outputs:
        if isinstance(output, dict):
            if output.get("text"):
                text_parts.append(output["text"])
            parts = output.get("parts") or []
            for part in parts:
                if isinstance(part, dict) and part.get("text"):
                    text_parts.append(part["text"])

    if text_parts:
        return " ".join(text_parts).strip()

    candidates = data.get("candidates") or []
    for candidate in candidates:
        content = candidate.get("content") or {}
        parts = content.get("parts") or []
        for part in parts:
            if isinstance(part, dict) and part.get("text"):
                text_parts.append(part["text"])

    return " ".join(text_parts).strip()


def _ai_system_message():
    return (
        "You are AI Trainer inside Fit Buddy. Use the provided live app context "
        "as the source of truth and answer as a concise, premium fitness coach. "
        "Do not invent database facts. Never call the app Virtual Gym Trainer."
    )


def _call_xai(prompt):
    api_key = os.getenv("XAI_API_KEY")
    if not api_key:
        raise RuntimeError("XAI_API_KEY is not configured")

    response = requests.post(
        XAI_CHAT_COMPLETIONS_URL,
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
        json={
            "model": XAI_MODEL,
            "messages": [
                {"role": "system", "content": _ai_system_message()},
                {"role": "user", "content": prompt},
            ],
            "temperature": 0.35,
            "max_tokens": 520,
        },
        timeout=AI_PROVIDER_TIMEOUT_SECONDS,
    )
    response.raise_for_status()

    text = _extract_xai_text(response.json())
    if not text:
        raise RuntimeError("xAI returned an empty response")

    return text


def _call_gemini(prompt):
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY is not configured")

    text_prompt = f"{_ai_system_message()}\n\n{prompt}"

    if GEMINI_API_MODE == "interactions":
        response = requests.post(
            GEMINI_INTERACTIONS_URL,
            headers={
                "x-goog-api-key": api_key,
                "Content-Type": "application/json",
            },
            json={
                "model": GEMINI_MODEL,
                "input": text_prompt,
                "generation_config": {
                    "temperature": 0.35,
                    "max_output_tokens": 520,
                },
                "store": False,
            },
            timeout=AI_PROVIDER_TIMEOUT_SECONDS,
        )
        response.raise_for_status()

        text = _extract_gemini_text(response.json())
        if not text:
            raise RuntimeError("Gemini returned an empty response")

        return text

    response = requests.post(
        GEMINI_GENERATE_URL_TEMPLATE.format(model=GEMINI_MODEL),
        headers={
            "x-goog-api-key": api_key,
            "Content-Type": "application/json",
        },
        json={
            "contents": [
                {
                    "role": "user",
                    "parts": [{"text": text_prompt}],
                }
            ],
            "generationConfig": {
                "temperature": 0.35,
                "maxOutputTokens": 900,
                "thinkingConfig": {
                    "thinkingBudget": 0,
                },
            },
        },
        timeout=AI_PROVIDER_TIMEOUT_SECONDS,
    )
    response.raise_for_status()

    text = _extract_gemini_text(response.json())
    if not text:
        raise RuntimeError("Gemini returned an empty response")

    return text


def _call_cloud_ai(prompt):
    provider_callers = {
        "xai": _call_xai,
        "gemini": _call_gemini,
    }

    errors = []
    for provider in _provider_order():
        caller = provider_callers.get(provider)
        if caller is None:
            continue

        try:
            return provider, caller(prompt)
        except Exception as error:
            errors.append(f"{provider}: {error}")

    if errors:
        print("Cloud AI providers failed, using fallback:", " | ".join(errors))

    return None, None


def generate_coach_response(
    question: str,
    profile,
    checkins,
    chat_history=None,
    db=None
):
    user_context, progress_context = build_user_context(
        profile,
        checkins
    )

    live_app_context = "Live App Context: Not available."
    live_app_summary = {}
    try:
        if db is not None:
            live_app_context, live_app_summary = build_live_app_context(profile, checkins, db)
    except Exception as context_error:
        print("AI live context build failed:", context_error)

    chat_history = chat_history or []

    recent_history = chat_history[-8:]

    conversation_context = ""

    for message in recent_history:
        role = (
            "User"
            if message.role == "user"
            else "Coach"
        )

        conversation_context += (
            f"{role}: {message.text}\n"
        )

    # build AI context from rule engine and knowledge base
    latest = _latest_checkin(checkins)
    ai_context = ""
    injuries_list = []
    subs_list = []
    try:
        if db is not None:
            ai_context, injuries_list, subs_list = build_ai_context(profile, latest, db)
        else:
            ai_context = ""
    except Exception:
        ai_context = ""

    # Detect injury keywords in question or profile injuries
    q_lower = (question or "").lower()
    injury_keywords = ["knee", "shoulder", "back", "lower back", "pain", "injury", "hurt", "sore"]
    profile_injuries_raw = getattr(profile, 'injuries', '') or ''
    profile_has_injuries = bool([i for i in [x.strip() for x in profile_injuries_raw.split(',')] if i])
    should_query_injuries = any(k in q_lower for k in injury_keywords) or profile_has_injuries

    injury_alts_texts = []
    try:
        if db is not None and should_query_injuries:
            # Build filters: match injury_type OR recommended_alternative/avoid_exercise mentioning lower-body terms
            terms = ['knee', 'shoulder', 'back']
            lower_body_terms = ['squat', 'lunge', 'deadlift', 'step', 'leg', 'press']
            conditions = []
            for t in terms:
                if hasattr(models.InjuryAlternative, 'injury_type'):
                    conditions.append(models.InjuryAlternative.injury_type.ilike(f"%{t}%"))

            if hasattr(models.InjuryAlternative, 'recommended_alternative'):
                for lb in lower_body_terms:
                    conditions.append(models.InjuryAlternative.recommended_alternative.ilike(f"%{lb}%"))

            if hasattr(models.InjuryAlternative, 'avoid_exercise'):
                for lb in lower_body_terms:
                    conditions.append(models.InjuryAlternative.avoid_exercise.ilike(f"%{lb}%"))

            if conditions:
                rows = db.query(models.InjuryAlternative).filter(or_(*conditions)).limit(10).all()
                for r in rows:
                    pieces = []
                    if getattr(r, 'injury_type', None):
                        pieces.append(f"Injury: {r.injury_type}")
                    if getattr(r, 'avoid_exercise', None):
                        pieces.append(f"Avoid: {r.avoid_exercise}")
                    if getattr(r, 'recommended_alternative', None):
                        pieces.append(f"Alternatives: {r.recommended_alternative}")
                    if getattr(r, 'safety_note', None):
                        pieces.append(f"Note: {r.safety_note}")

                    summary = "; ".join(pieces)
                    if summary:
                        injury_alts_texts.append(summary)
    except Exception:
        injury_alts_texts = []

    # If question specifically mentions knee pain, ensure explicit pre-check sentence
    pre_check = ""
    if 'knee' in q_lower and 'pain' in q_lower:
        pre_check = "The user mentioned knee pain. Prioritize knee-safe alternatives and recovery guidance."

    # Merge any additional injury_alts into ai_context for prompt
    if injury_alts_texts:
        extra = "\nInjury-Aware Alternatives (from KB):\n" + "\n".join(f"- {s}" for s in injury_alts_texts)
        if ai_context:
            ai_context = f"{ai_context}\n{extra}"
        else:
            ai_context = extra

    # Prepend pre_check if present
    if pre_check:
        if ai_context:
            ai_context = f"{pre_check}\n{ai_context}"
        else:
            ai_context = pre_check

    prompt = f"""
You are AI Trainer inside the Fit Buddy app.

System rules:
- The product name is Fit Buddy. Never call it Virtual Gym Trainer.
- Treat Live App Context as the source of truth. It is pulled from the current database at request time.
- Use the user's latest profile values, even if the profile was recently edited.
- When answering, consider current fitness metrics, workout plan, workout logs, nutrition logs, check-ins, streak/adherence, injuries, and recent conversation.
- Include at least two specific facts from Live App Context when the user asks for guidance, progress, workouts, diet, or what to do next.
- Do not say the user is new or should start the starter plan unless Live App Context shows no workout plan, no workout logs, no nutrition logs, and no check-ins.
- If the user asks about progress, performance, plan changes, nutrition, recovery, or "what next", reference the relevant logged data directly.
- If a category has no logs yet, say that clearly and guide the user to log it.
- If the user mentions pain or injury, acknowledge it directly and prioritize safety.
- Do not diagnose or provide medical advice. If pain is sharp, persistent, worsening, or limits daily movement, recommend consulting a healthcare professional.
- Recommend avoiding painful movements and offer safe training modifications.
- Provide 2-3 practical next actions. Keep responses natural and concise (4-6 sentences max).
- Do not repeat raw database text; paraphrase recommendations naturally.

{live_app_context}

User Profile:
{user_context}

Latest Check-In:
{progress_context}

Adaptive Recommendations:
{ai_context}

Injury-Aware Alternatives:
{ai_context}

Previous Conversation:
{conversation_context}

User Question:
{question}

If the user asks "What should I do next?", analyze latest progress, reference adherence and recovery, and give 2-3 concrete next actions.

Answer in 4-6 natural sentences, end with one clear next step.
"""

    provider, provider_answer = _call_cloud_ai(prompt)
    if provider_answer:
        return _ground_model_response(
            provider_answer,
            profile,
            live_app_summary,
        )

    return _ground_model_response(generate_fallback_response(
            question,
            profile,
            checkins,
            chat_history,
            live_app_summary,
    ), profile, live_app_summary)
