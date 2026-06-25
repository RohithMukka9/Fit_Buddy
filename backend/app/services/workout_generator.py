from app.models import WorkoutTemplate, WorkoutExercise
from app.services.profile_normalization import normalize_goal, normalize_level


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

    templates = db.query(WorkoutTemplate).filter(
    WorkoutTemplate.goal == normalized_goal,
    WorkoutTemplate.level == normalized_level,
    WorkoutTemplate.location == location,).order_by(
    WorkoutTemplate.day_number.asc()).all()

    if not templates:
        templates = db.query(WorkoutTemplate).filter(
            WorkoutTemplate.goal == normalized_goal,
            WorkoutTemplate.level == normalized_level,
        ).order_by(
            WorkoutTemplate.day_number.asc()
        ).all()

    if not templates:
        templates = db.query(WorkoutTemplate).filter(
            WorkoutTemplate.goal == normalized_goal
        ).order_by(
            WorkoutTemplate.day_number.asc()
        ).all()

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
