import pandas as pd
import sys
from pathlib import Path

sys.path.append(
    str(Path(__file__).resolve().parent.parent)
)
from app.database import SessionLocal, Base, engine
from app.models import WorkoutTemplate, WorkoutExercise
from app.services.profile_normalization import normalize_goal, normalize_level


EXCEL_FILE = (
    Path(__file__).resolve().parent.parent
    / "Virtual_Gym_Trainer_Complete_Production_Knowledge_Base.xlsx"
)


def clean_value(value):
    if pd.isna(value):
        return None

    return value


def seed_workout_templates(db):
    df = pd.read_excel(EXCEL_FILE, sheet_name="Workout_Templates")

    for _, row in df.iterrows():
        template = WorkoutTemplate(
            template_id=str(row.get("template_id")),
            goal=normalize_goal(clean_value(row.get("goal"))),
            level=normalize_level(clean_value(row.get("level"))),
            location=clean_value(row.get("location")),
            day_number=int(row.get("day_number")),
            day_name=clean_value(row.get("day_name")),
            focus=clean_value(row.get("focus")),
            focus_description=clean_value(row.get("focus_description")),
            duration_min=int(row.get("duration_min")),
            intensity=clean_value(row.get("intensity")),
            notes=clean_value(row.get("notes")),
        )

        db.merge(template)

    db.commit()


def seed_workout_exercises(db):
    df = pd.read_excel(EXCEL_FILE, sheet_name="Workout_Exercises")

    db.query(WorkoutExercise).delete()

    for _, row in df.iterrows():
        exercise = WorkoutExercise(
            template_id=str(row.get("template_id")),
            sequence=int(row.get("sequence")),
            exercise=clean_value(row.get("exercise")),
            equipment_context=clean_value(row.get("equipment_context")),
            sets=int(row.get("sets")),
            reps_or_duration=clean_value(row.get("reps_or_duration")),
            rest_sec=int(row.get("rest_sec")),
            tempo=clean_value(row.get("tempo")),
            coaching_cues=clean_value(row.get("coaching_cues")),
            alternative_note=clean_value(row.get("alternative_note")),
        )

        db.add(exercise)

    db.commit()


def main():
    Base.metadata.create_all(bind=engine)

    db = SessionLocal()

    try:
        print("Seeding workout templates...")
        seed_workout_templates(db)

        print("Seeding workout exercises...")
        seed_workout_exercises(db)

        print("Workout knowledge base seeded successfully.")

    finally:
        db.close()


if __name__ == "__main__":
    main()
