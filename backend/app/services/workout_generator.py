from copy import deepcopy

from app.data.workout_data import (
    BEGINNER_FULL_BODY_PLAN,
    FAT_LOSS_PLAN,
    GENERAL_FITNESS_PLAN,
    MUSCLE_GAIN_PLAN,
)
from app.models import WorkoutTemplate, WorkoutExercise
from app.services.profile_normalization import normalize_goal, normalize_level


def goal_query_values(normalized_goal):
    values = {
        "Lose Weight": ["Lose Weight", "Weight Loss", "Fat Loss"],
        "BodyBuilding": [
            "BodyBuilding",
            "Muscle Gain / Bodybuilding",
            "Muscle Gain",
        ],
        "Strength": ["Strength"],
        "Endurance": ["Endurance"],
    }

    return values.get(normalized_goal, [normalized_goal])


def build_fallback_plan(normalized_goal, normalized_level, workout_days):
    if normalized_goal == "BodyBuilding":
        plan = deepcopy(MUSCLE_GAIN_PLAN)
    elif normalized_goal == "Lose Weight":
        plan = deepcopy(FAT_LOSS_PLAN)
    elif normalized_level == "Beginner":
        plan = deepcopy(BEGINNER_FULL_BODY_PLAN)
    else:
        plan = deepcopy(GENERAL_FITNESS_PLAN)

    base_schedule = plan.get("weekly_schedule", [])
    if not base_schedule:
        base_schedule = deepcopy(BEGINNER_FULL_BODY_PLAN["weekly_schedule"])

    target_days = max(1, int(workout_days or plan.get("days_per_week") or 3))
    expanded_schedule = []

    for index in range(target_days):
        day = deepcopy(base_schedule[index % len(base_schedule)])
        day["day"] = f"Day {index + 1}"
        day.setdefault(
            "focus_description",
            "A balanced training session generated from Fit Buddy's bundled workout plan.",
        )
        day.setdefault("duration_min", 45)
        day.setdefault("intensity", normalized_level)
        expanded_schedule.append(day)

    plan["plan_name"] = f"{normalized_goal} {normalized_level} Workout Plan"
    plan["days_per_week"] = len(expanded_schedule)
    plan["focus"] = normalized_goal
    plan["weekly_schedule"] = expanded_schedule
    plan["warmup_guidance"] = (
        "Warm up with stretching, mobility, or basic low-intensity exercises "
        "for 15-30 minutes before training. Cool down after the workout."
    )
    plan["trainer_note"] = (
        "This plan is using Fit Buddy's bundled workout fallback because "
        "no matching production workout template was found."
    )

    return plan


def generate_workout_plan(
    goal,
    experience_level,
    workout_days=6,
    db=None,
    location="Gym"
):
    if db is None:
        return {
            "plan_name": "Workout Plan Not Available",
            "days_per_week": workout_days,
            "focus": "Database connection missing",
            "weekly_schedule": [],
            "cardio": "",
            "warmup_guidance": "Warm up with light stretching or easy movement for 15-30 minutes before training, and cool down after your workout.",
            "trainer_note": "Workout database is not connected.",
        }

    normalized_goal = normalize_goal(goal)
    normalized_level = normalize_level(experience_level)
    goal_values = goal_query_values(normalized_goal)

    templates = db.query(WorkoutTemplate).filter(
        WorkoutTemplate.goal.in_(goal_values),
        WorkoutTemplate.level == normalized_level,
        WorkoutTemplate.location == location,
    ).order_by(
        WorkoutTemplate.day_number.asc()
    ).all()

    if not templates:
        templates = db.query(WorkoutTemplate).filter(
            WorkoutTemplate.goal.in_(goal_values),
            WorkoutTemplate.level == normalized_level,
        ).order_by(
            WorkoutTemplate.day_number.asc()
        ).all()

    if not templates:
        templates = db.query(WorkoutTemplate).filter(
            WorkoutTemplate.goal.in_(goal_values)
        ).order_by(
            WorkoutTemplate.day_number.asc()
        ).all()

    if not templates:
        return build_fallback_plan(
            normalized_goal,
            normalized_level,
            workout_days,
        )

    selected_templates = templates[:workout_days]

    weekly_schedule = []

    for template in selected_templates:
        exercises = db.query(WorkoutExercise).filter(
            WorkoutExercise.template_id == template.template_id
        ).order_by(
            WorkoutExercise.sequence.asc()
        ).all()

        weekly_schedule.append({
            "day": template.day_name,
            "type": template.focus,
            "focus_description": template.focus_description,
            "duration_min": template.duration_min,
            "intensity": template.intensity,
            "exercises": [
                {
                    "name": exercise.exercise,
                    "sets": exercise.sets,
                    "reps": exercise.reps_or_duration,
                    "rest_sec": exercise.rest_sec,
                    "tempo": exercise.tempo,
                    "coaching_cues": exercise.coaching_cues,
                    "alternative_note": exercise.alternative_note,
                }
                for exercise in exercises
            ],
        })

    return {
        "plan_name": f"{normalized_goal} {normalized_level} Workout Plan",
        "days_per_week": len(weekly_schedule),
        "focus": normalized_goal,
        "weekly_schedule": weekly_schedule,
        "cardio": "Follow cardio guidance from your plan and coach recommendations.",
        "warmup_guidance": "Warm up with stretching, mobility, or basic low-intensity exercises for 15-30 minutes before training. Cool down with easy movement and stretching after the workout.",
        "trainer_note": "This plan is generated from the production workout knowledge base.",
    }
