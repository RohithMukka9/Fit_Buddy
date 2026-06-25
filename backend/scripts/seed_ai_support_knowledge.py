import sys
from pathlib import Path
import pandas as pd
sys.path.append(
    str(Path(__file__).resolve().parent.parent)
)

import pandas as pd

from app.database import SessionLocal, Base, engine
from app.models import (
    ExerciseSubstitution,
    InjuryAlternative,
    AIRule,
)


EXCEL_FILE = (
    Path(__file__).resolve().parent.parent
    / "Virtual_Gym_Trainer_Complete_Production_Knowledge_Base.xlsx"
)


def clean_value(value):
    if pd.isna(value):
        return None

    return value


def safe_int(value):
    if pd.isna(value):
        return None

    return int(value)


def seed_exercise_substitutions(db):
    df = pd.read_excel(
        EXCEL_FILE,
        sheet_name="Exercise_Substitutions"
    )

    db.query(ExerciseSubstitution).delete()

    for _, row in df.iterrows():
        item = ExerciseSubstitution(
            original_exercise=clean_value(
                row.get("original_exercise")
            ),
            substitute_exercise=clean_value(
                row.get("substitute_exercise")
            ),
            reason=clean_value(row.get("reason")),
            equipment_needed=clean_value(
                row.get("equipment_needed")
            ),
            difficulty_level=clean_value(
                row.get("difficulty_level")
            ),
            notes=clean_value(row.get("notes")),
        )

        db.add(item)

    db.commit()


def seed_injury_alternatives(db):
    df = pd.read_excel(
        EXCEL_FILE,
        sheet_name="Injury_Alternatives"
    )

    db.query(InjuryAlternative).delete()

    for _, row in df.iterrows():
        item = InjuryAlternative(
            injury_type=clean_value(row.get("injury_type")),
            avoid_exercise=clean_value(
                row.get("avoid_exercise")
            ),
            recommended_alternative=clean_value(
                row.get("recommended_alternative")
            ),
            reason=clean_value(row.get("reason")),
            safety_note=clean_value(row.get("safety_note")),
        )

        db.add(item)

    db.commit()


def seed_ai_rules(db):
    df = pd.read_excel(
        EXCEL_FILE,
        sheet_name="AI_Rules"
    )

    db.query(AIRule).delete()

    for _, row in df.iterrows():
        item = AIRule(
            rule_category=clean_value(
                row.get("rule_category")
            ),
            condition=clean_value(row.get("condition")),
            recommendation=clean_value(
                row.get("recommendation")
            ),
            priority=clean_value(row.get("priority")),
        )

        db.add(item)

    db.commit()


def main():
    Base.metadata.create_all(bind=engine)

    db = SessionLocal()

    try:
        print("Seeding exercise substitutions...")
        seed_exercise_substitutions(db)

        print("Seeding injury alternatives...")
        seed_injury_alternatives(db)

        print("Seeding AI rules...")
        seed_ai_rules(db)

        print("AI support knowledge base seeded successfully.")

    finally:
        db.close()


if __name__ == "__main__":
    main()
