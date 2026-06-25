from app.database import SessionLocal
from app import models

db = SessionLocal()
rows = db.query(models.DietPlan).order_by(models.DietPlan.day_number, models.DietPlan.meal).limit(50).all()
for r in rows:
    print(r.day_number, r.meal, repr(r.food_items), r.calories, r.protein_g)
print('COUNT', len(rows))
db.close()