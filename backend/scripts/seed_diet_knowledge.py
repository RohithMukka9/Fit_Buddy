import sys
from pathlib import Path

sys.path.append(
    str(Path(__file__).resolve().parent.parent)
)

import pandas as pd

from app.database import SessionLocal, Base, engine
from app.models import CalorieScaling, DietPlan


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


def safe_float(value):
    if pd.isna(value):
        return None

    return float(value)


def seed_calorie_scaling(db):
    df = pd.read_excel(
        EXCEL_FILE,
        sheet_name="Calorie_Scaling"
    )

    db.query(CalorieScaling).delete()

    for _, row in df.iterrows():
        item = CalorieScaling(
            goal=clean_value(row.get("goal")),
            sex=clean_value(row.get("sex")),
            level=clean_value(row.get("level")),
            kcal_per_kg_day=safe_float(
                row.get("kcal_per_kg_day")
            ),
            protein_target=clean_value(
                row.get("protein_target")
            ),
            carb_target=clean_value(
                row.get("carb_target")
            ),
            fat_target=clean_value(
                row.get("fat_target")
            ),
            notes=clean_value(row.get("notes")),
        )

        db.add(item)

    db.commit()


def seed_diet_plans(db):
    df = pd.read_excel(
        EXCEL_FILE,
        sheet_name="Diet_Plans"
    )

    db.query(DietPlan).delete()

    for _, row in df.iterrows():
        item = DietPlan(
            diet_id=str(row.get("diet_id")),
            goal=clean_value(row.get("goal")),
            sex=clean_value(row.get("sex")),
            level=clean_value(row.get("level")),
            diet_variant=clean_value(
                row.get("diet_variant")
            ),
            day_number=safe_int(row.get("day_number")),
            day_name=clean_value(row.get("day_name")),
            meal=clean_value(row.get("meal")),
            food_items=clean_value(row.get("food_items")),
            calories=safe_int(row.get("calories")),
            protein_g=safe_float(row.get("protein_g")),
            carbs_g=safe_float(row.get("carbs_g")),
            fat_g=safe_float(row.get("fat_g")),
            notes=clean_value(row.get("notes")),
        )

        db.merge(item)

    db.commit()


def main():
    Base.metadata.create_all(bind=engine)

    db = SessionLocal()

    try:
        print("Seeding calorie scaling...")
        seed_calorie_scaling(db)

        print("Seeding diet plans...")
        seed_diet_plans(db)

        print("Diet knowledge base seeded successfully.")

    finally:
        db.close()


if __name__ == "__main__":
    main()
