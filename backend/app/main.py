import os

from fastapi import FastAPI, Depends, HTTPException, Header
from sqlalchemy.orm import Session
from sqlalchemy import inspect, text

from app.database import Base, engine, SessionLocal
from app import models, schemas
from app.services.ai_coach import (
    generate_coach_response
)
from fastapi.middleware.cors import CORSMiddleware

from app.services.fitness_calculator import (
    calculate_bmi,
    calculate_bmr,
    calculate_tdee,
    calculate_goal_calories
)

from app.services.diet_generator import generate_diet_plan
from app.services.workout_generator import generate_workout_plan
from app.services.rule_engine import (
    generate_rule_based_recommendations
)
from app.services.progress_analytics import generate_progress_analytics
from app.services.profile_normalization import (
    normalize_diet_preference,
    normalize_goal,
    normalize_level,
)
from datetime import datetime, timedelta

from app.services.auth_service import (
    hash_password,
    verify_password,
    create_access_token,
    decode_access_token
)

Base.metadata.create_all(bind=engine)

def ensure_schema_columns():
    column_specs = {
        "progress_checkins": {
            "checkin_date": "VARCHAR",
        },
        "workout_sessions": {
            "workout_date": "VARCHAR",
        },
        "exercise_logs": {
            "actual_sets": "INTEGER",
            "actual_reps": "VARCHAR",
        },
    }

    inspector = inspect(engine)
    table_names = set(inspector.get_table_names())

    with engine.begin() as connection:
        for table_name, columns in column_specs.items():
            if table_name not in table_names:
                continue

            existing_columns = {
                column["name"]
                for column in inspector.get_columns(table_name)
            }

            for column_name, column_type in columns.items():
                if column_name not in existing_columns:
                    connection.execute(
                        text(
                            f"ALTER TABLE {table_name} "
                            f"ADD COLUMN {column_name} {column_type}"
                        )
                    )


ensure_schema_columns()

app = FastAPI()

def get_cors_origins():
    raw_origins = os.getenv(
        "FRONTEND_ORIGINS",
        "http://localhost:3000,http://127.0.0.1:3000",
    )

    return [
        origin.strip()
        for origin in raw_origins.split(",")
        if origin.strip()
    ]


app.add_middleware(
    CORSMiddleware,
    allow_origins=get_cors_origins(),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def today_iso():
    return datetime.utcnow().date().isoformat()


def parse_iso_date(value):
    if not value:
        return None

    try:
        return datetime.fromisoformat(str(value)[:10]).date()
    except ValueError:
        return None


def water_target_liters(weight_kg):
    return round(max(float(weight_kg or 0) * 0.035, 2.0), 1)


def clamp_percent(value):
    try:
        return max(0, min(100, round(float(value))))
    except (TypeError, ValueError):
        return 0


def macro_adherence_score(current, target):
    if not target:
        return 0

    score = 100 - (abs(float(current or 0) - float(target)) / float(target)) * 100
    return clamp_percent(score)


def build_targets(profile, db):
    bmr = calculate_bmr(
        profile.weight_kg,
        profile.height_cm,
        profile.age,
        profile.gender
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
        db
    )

    macros = diet_plan.get("macros", {})

    return {
        "fitness_report": {
            "bmi": calculate_bmi(profile.weight_kg, profile.height_cm),
            "bmr": bmr,
            "tdee": tdee,
            "goal_calories": goal_calories,
        },
        "diet_plan": diet_plan,
        "nutrition_targets": {
            "calories": goal_calories,
            "protein_g": macros.get("protein_g", 0),
            "carbs_g": macros.get("carbs_g", 0),
            "fats_g": macros.get("fats_g", 0),
            "water_liters": water_target_liters(profile.weight_kg),
        },
    }


def nutrition_summary_for_date(db, profile_id, log_date, targets):
    logs = db.query(models.NutritionLog).filter(
        models.NutritionLog.profile_id == profile_id,
        models.NutritionLog.log_date == log_date,
    ).all()

    totals = {
        "calories": round(sum(float(item.calories or 0) for item in logs), 1),
        "protein_g": round(sum(float(item.protein_g or 0) for item in logs), 1),
        "carbs_g": round(sum(float(item.carbs_g or 0) for item in logs), 1),
        "fats_g": round(sum(float(item.fats_g or 0) for item in logs), 1),
        "water_liters": round(sum(float(item.water_liters or 0) for item in logs), 2),
    }

    return {
        "date": log_date,
        "logs": logs,
        "totals": totals,
        "metrics": {
            "calories": {
                "current": totals["calories"],
                "target": targets["calories"],
                "percent": clamp_percent((totals["calories"] / max(targets["calories"], 1)) * 100),
            },
            "protein": {
                "current": totals["protein_g"],
                "target": targets["protein_g"],
                "percent": clamp_percent((totals["protein_g"] / max(targets["protein_g"], 1)) * 100),
            },
            "carbs": {
                "current": totals["carbs_g"],
                "target": targets["carbs_g"],
                "percent": clamp_percent((totals["carbs_g"] / max(targets["carbs_g"], 1)) * 100),
            },
            "fats": {
                "current": totals["fats_g"],
                "target": targets["fats_g"],
                "percent": clamp_percent((totals["fats_g"] / max(targets["fats_g"], 1)) * 100),
            },
            "water": {
                "current": totals["water_liters"],
                "target": targets["water_liters"],
                "percent": clamp_percent((totals["water_liters"] / max(targets["water_liters"], 1)) * 100),
            },
        },
    }


def diet_score_from_summary(summary, targets):
    totals = summary["totals"]
    scores = [
        macro_adherence_score(totals["calories"], targets["calories"]),
        macro_adherence_score(totals["protein_g"], targets["protein_g"]),
        macro_adherence_score(totals["carbs_g"], targets["carbs_g"]),
        macro_adherence_score(totals["fats_g"], targets["fats_g"]),
    ]

    if not summary["logs"]:
        return 0

    return round(sum(scores) / len(scores))


def workout_summary_for_date(db, profile_id, log_date):
    sessions = db.query(models.WorkoutSession).filter(
        models.WorkoutSession.profile_id == profile_id,
        models.WorkoutSession.workout_date == log_date,
    ).all()

    logs = []
    for session in sessions:
        logs.extend(
            db.query(models.ExerciseLog).filter(
                models.ExerciseLog.session_id == session.id
            ).all()
        )

    planned = len(logs)
    completed = sum(1 for item in logs if int(item.completed or 0) == 1)

    return {
        "date": log_date,
        "sessions": sessions,
        "planned_exercises": planned,
        "completed_exercises": completed,
        "percent": clamp_percent((completed / max(planned, 1)) * 100) if planned else 0,
    }

@app.get("/")
def home():
    return {"message": "Virtual Gym Trainer Backend Running"}

@app.post("/profiles", response_model=schemas.UserProfileResponse)
def create_profile(
    profile: schemas.UserProfileCreate,
    db: Session = Depends(get_db)
):
    hashed_password = hash_password(profile.password)

    profile_data = profile.model_dump()

    # Remove plain password before saving to database
    profile_data.pop("password")
    profile_data["goal"] = normalize_goal(profile_data.get("goal"))
    profile_data["activity_level"] = normalize_level(profile_data.get("activity_level"))
    profile_data["experience_level"] = normalize_level(profile_data.get("experience_level"))
    profile_data["diet_preference"] = normalize_diet_preference(
        profile_data.get("diet_preference")
    )

    new_profile = models.UserProfile(
        **profile_data,
        hashed_password=hashed_password
    )

    db.add(new_profile)
    db.commit()
    db.refresh(new_profile)

    return new_profile


@app.get("/fitness-report/{profile_id}")
def get_fitness_report(
    profile_id: int,
    db: Session = Depends(get_db)
):

    profile = db.query(models.UserProfile).filter(
        models.UserProfile.id == profile_id
    ).first()

    if not profile:
        return {"error": "Profile not found"}

    bmi = calculate_bmi(
        profile.weight_kg,
        profile.height_cm
    )

    bmr = calculate_bmr(
        profile.weight_kg,
        profile.height_cm,
        profile.age,
        profile.gender
    )

    tdee = calculate_tdee(
        bmr,
        profile.activity_level
    )

    goal_calories = calculate_goal_calories(
        tdee,
        profile.goal
    )

    return {
        "name": profile.name,
        "bmi": bmi,
        "bmr": bmr,
        "tdee": tdee,
        "goal_calories": goal_calories
    }



@app.get("/workout-plan/{profile_id}")
def get_workout_plan(
    profile_id: int,
    location: str = "Gym",
    db: Session = Depends(get_db)
):
    profile = db.query(models.UserProfile).filter(
        models.UserProfile.id == profile_id
    ).first()

    if not profile:
        return {"error": "Profile not found"}

    workout_plan = generate_workout_plan(
        profile.goal,
        profile.experience_level,
        profile.workout_days,
        db,
        location
    )

    return {
        "name": profile.name,
        "goal": profile.goal,
        "experience_level": profile.experience_level,
        "workout_plan": workout_plan
    }




@app.get("/diet-plan/{profile_id}")
def get_diet_plan(
    profile_id: int,
    db: Session = Depends(get_db)
):
    profile = db.query(models.UserProfile).filter(
        models.UserProfile.id == profile_id
    ).first()

    if not profile:
        return {"error": "Profile not found"}

    bmr = calculate_bmr(
        profile.weight_kg,
        profile.height_cm,
        profile.age,
        profile.gender
    )

    tdee = calculate_tdee(
        bmr,
        profile.activity_level
    )

    goal_calories = calculate_goal_calories(
        tdee,
        profile.goal
    )

    diet_plan = generate_diet_plan(
        profile.weight_kg,
        profile.goal,
        goal_calories,
        profile.diet_preference,
        profile.gender,
        profile.experience_level,
        db
    )

    return {
        "name": profile.name,
        "goal": profile.goal,
        "diet_preference": profile.diet_preference,
        "diet_plan": diet_plan
    }


@app.get("/trainer-report/{profile_id}")
def get_trainer_report(
    profile_id: int,
    db: Session = Depends(get_db)
):
    profile = db.query(models.UserProfile).filter(
        models.UserProfile.id == profile_id
    ).first()

    if not profile:
        return {"error": "Profile not found"}

    bmi = calculate_bmi(
        profile.weight_kg,
        profile.height_cm
    )

    bmr = calculate_bmr(
        profile.weight_kg,
        profile.height_cm,
        profile.age,
        profile.gender
    )

    tdee = calculate_tdee(
        bmr,
        profile.activity_level
    )

    goal_calories = calculate_goal_calories(
        tdee,
        profile.goal
    )

    workout_plan = generate_workout_plan(
        profile.goal,
        profile.experience_level,
        profile.workout_days,
        db,
        "Gym"
    )

    diet_plan = generate_diet_plan(
        profile.weight_kg,
        profile.goal,
        goal_calories,
        profile.diet_preference,
        profile.gender,
        profile.experience_level,
        db
    )

    latest_checkin = db.query(
        models.WeeklyCheckIn
    ).filter(
        models.WeeklyCheckIn.profile_id == profile_id
    ).order_by(
        models.WeeklyCheckIn.id.desc()
    ).first()

    checkins = db.query(models.ProgressCheckIn).filter(
        models.ProgressCheckIn.profile_id == profile_id
    ).order_by(
        models.ProgressCheckIn.id.desc()
    ).all()

    adaptive_recommendations = generate_rule_based_recommendations(
        profile,
        latest_checkin,
        db,
    )

    progress_analytics = generate_progress_analytics(profile, checkins)

    latest_checkin_data = None

    if latest_checkin:
        latest_checkin_data = {
            "current_weight_kg": latest_checkin.current_weight_kg,
            "sleep_hours": latest_checkin.sleep_hours,
            "energy_level": latest_checkin.energy_level,
            "workout_completion": latest_checkin.workout_completion,
            "diet_adherence": latest_checkin.diet_adherence,
            "notes": latest_checkin.notes
        }

    return {
        "profile": {
            "id": profile.id,
            "name": profile.name,
            "email": profile.email,
            "age": profile.age,
            "gender": profile.gender,
            "height_cm": profile.height_cm,
            "weight_kg": profile.weight_kg,
            "goal": profile.goal,
            "activity_level": profile.activity_level,
            "diet_preference": profile.diet_preference,
            "injuries": profile.injuries,
            "experience_level": profile.experience_level,
            "workout_days": profile.workout_days,
        },
        "fitness_report": {
            "bmi": bmi,
            "bmr": bmr,
            "tdee": tdee,
            "goal_calories": goal_calories
        },
        "workout_plan": workout_plan,
        "diet_plan": diet_plan,
        "latest_weekly_checkin": latest_checkin_data,
        "adaptive_recommendations": adaptive_recommendations,
        "progress_analytics": progress_analytics,
        "trainer_message": "This is your updated trainer report based on your profile and latest weekly check-in."
    }


@app.post("/weekly-checkin", response_model=schemas.WeeklyCheckInResponse)
def create_weekly_checkin(
    checkin: schemas.WeeklyCheckInCreate,
    db: Session = Depends(get_db)
):
    profile = db.query(models.UserProfile).filter(
        models.UserProfile.id == checkin.profile_id
    ).first()

    if not profile:
        return {"error": "Profile not found"}

    new_checkin = models.WeeklyCheckIn(
        **checkin.model_dump()
    )

    db.add(new_checkin)
    db.commit()
    db.refresh(new_checkin)

    return new_checkin



@app.get("/adaptive-recommendations/{profile_id}")
def get_adaptive_recommendations(
    profile_id: int,
    db: Session = Depends(get_db)
):

    profile = db.query(models.UserProfile).filter(
        models.UserProfile.id == profile_id
    ).first()

    if not profile:
        return {"error": "Profile not found"}

    latest_checkin = db.query(
        models.WeeklyCheckIn
    ).filter(
        models.WeeklyCheckIn.profile_id == profile_id
    ).order_by(
        models.WeeklyCheckIn.id.desc()
    ).first()

    recommendations = generate_rule_based_recommendations(
        profile,
        latest_checkin,
        db,
    )

    return {
        "name": profile.name,
        "goal": profile.goal,
        "recommendations": recommendations
    }


@app.get("/profiles")
def get_all_profiles(db: Session = Depends(get_db)):
    profiles = db.query(models.UserProfile).all()
    return profiles


@app.post("/workout-sessions", response_model=schemas.WorkoutSessionResponse)
def create_workout_session(
    session_in: schemas.WorkoutSessionCreate,
    db: Session = Depends(get_db)
):
    profile = db.query(models.UserProfile).filter(models.UserProfile.id == session_in.profile_id).first()
    if not profile:
        return {"error": "Profile not found"}

    now = datetime.utcnow().isoformat()
    session = models.WorkoutSession(
        profile_id=session_in.profile_id,
        workout_day=session_in.workout_day,
        workout_type=session_in.workout_type,
        location=session_in.location,
        status="started",
        workout_date=session_in.workout_date or today_iso(),
        started_at=now,
    )

    db.add(session)
    db.commit()
    db.refresh(session)

    exercises_out = []
    for ex in session_in.exercises:
        name = ex.get('name') or ex.get('exercise_name') or ex.get('exercise')
        sets = ex.get('sets')
        reps = ex.get('reps') or ex.get('reps_or_duration')

        log = models.ExerciseLog(
            session_id=session.id,
            exercise_name=name,
            sets=sets,
            reps=reps,
            actual_sets=ex.get('actual_sets'),
            actual_reps=ex.get('actual_reps'),
            completed=0,
        )
        db.add(log)
        db.commit()
        db.refresh(log)
        exercises_out.append(log)

    return {
        "id": session.id,
        "profile_id": session.profile_id,
        "workout_day": session.workout_day,
        "workout_type": session.workout_type,
        "location": session.location,
        "status": session.status,
        "workout_date": session.workout_date,
        "started_at": session.started_at,
        "completed_at": session.completed_at,
        "exercises": exercises_out,
    }


@app.get("/workout-sessions/{profile_id}")
def get_workout_sessions(profile_id: int, db: Session = Depends(get_db)):
    sessions = db.query(models.WorkoutSession).filter(models.WorkoutSession.profile_id == profile_id).order_by(models.WorkoutSession.id.desc()).all()
    out = []
    for s in sessions:
        logs = db.query(models.ExerciseLog).filter(models.ExerciseLog.session_id == s.id).all()
        out.append({
            "id": s.id,
            "profile_id": s.profile_id,
            "workout_day": s.workout_day,
            "workout_type": s.workout_type,
            "location": s.location,
            "status": s.status,
            "workout_date": s.workout_date,
            "started_at": s.started_at,
            "completed_at": s.completed_at,
            "exercises": logs,
        })

    return out


@app.put("/exercise-logs/{exercise_log_id}")
def update_exercise_log(exercise_log_id: int, payload: schemas.ExerciseLogUpdate, db: Session = Depends(get_db)):
    log = db.query(models.ExerciseLog).filter(models.ExerciseLog.id == exercise_log_id).first()
    if not log:
        return {"error": "Exercise log not found"}

    if payload.completed is not None:
        log.completed = 1 if payload.completed else 0
    if payload.actual_sets is not None:
        log.actual_sets = payload.actual_sets
    if payload.actual_reps is not None:
        log.actual_reps = payload.actual_reps
    if payload.notes is not None:
        log.notes = payload.notes

    db.add(log)
    db.commit()
    db.refresh(log)

    return log


@app.put("/workout-sessions/{session_id}/complete")
def complete_workout_session(session_id: int, db: Session = Depends(get_db)):
    session = db.query(models.WorkoutSession).filter(models.WorkoutSession.id == session_id).first()
    if not session:
        return {"error": "Session not found"}

    session.status = 'completed'
    session.completed_at = datetime.utcnow().isoformat()
    db.add(session)
    db.commit()
    db.refresh(session)

    return session


@app.post("/workout-sessions/complete-day", response_model=schemas.WorkoutSessionResponse)
def complete_workout_day(
    completion: schemas.WorkoutDayCompletionCreate,
    db: Session = Depends(get_db)
):
    profile = db.query(models.UserProfile).filter(
        models.UserProfile.id == completion.profile_id
    ).first()

    if not profile:
        raise HTTPException(status_code=404, detail="Profile not found")

    now = datetime.utcnow().isoformat()
    workout_date = completion.workout_date or today_iso()
    session = db.query(models.WorkoutSession).filter(
        models.WorkoutSession.profile_id == completion.profile_id,
        models.WorkoutSession.workout_day == completion.workout_day,
        models.WorkoutSession.location == completion.location,
        models.WorkoutSession.workout_date == workout_date,
    ).first()

    if session:
        db.query(models.ExerciseLog).filter(
            models.ExerciseLog.session_id == session.id
        ).delete()
        session.workout_type = completion.workout_type
        session.status = "completed"
        session.completed_at = now
    else:
        session = models.WorkoutSession(
            profile_id=completion.profile_id,
            workout_day=completion.workout_day,
            workout_type=completion.workout_type,
            location=completion.location,
            status="completed",
            workout_date=workout_date,
            started_at=now,
            completed_at=now,
        )
        db.add(session)

    db.commit()
    db.refresh(session)

    logs = []
    for exercise in completion.exercises:
        log = models.ExerciseLog(
            session_id=session.id,
            exercise_name=exercise.name,
            sets=exercise.sets,
            reps=exercise.reps,
            actual_sets=exercise.actual_sets,
            actual_reps=exercise.actual_reps,
            completed=1 if exercise.completed else 0,
            notes=exercise.notes,
        )
        db.add(log)
        db.commit()
        db.refresh(log)
        logs.append(log)

    return {
        "id": session.id,
        "profile_id": session.profile_id,
        "workout_day": session.workout_day,
        "workout_type": session.workout_type,
        "location": session.location,
        "status": session.status,
        "workout_date": session.workout_date,
        "started_at": session.started_at,
        "completed_at": session.completed_at,
        "exercises": logs,
    }


@app.get("/workout-summary/{profile_id}")
def get_workout_summary(
    profile_id: int,
    date: str | None = None,
    db: Session = Depends(get_db)
):
    log_date = date or today_iso()
    return workout_summary_for_date(db, profile_id, log_date)

@app.get("/weekly-checkins/{profile_id}")
def get_weekly_checkins(
    profile_id: int,
    db: Session = Depends(get_db)
):
    checkins = db.query(models.WeeklyCheckIn).filter(
        models.WeeklyCheckIn.profile_id == profile_id
    ).order_by(
        models.WeeklyCheckIn.id.desc()
    ).all()

    return checkins


@app.post("/nutrition-logs", response_model=schemas.NutritionLogResponse)
def create_nutrition_log(
    nutrition_log: schemas.NutritionLogCreate,
    db: Session = Depends(get_db)
):
    profile = db.query(models.UserProfile).filter(
        models.UserProfile.id == nutrition_log.profile_id
    ).first()

    if not profile:
        raise HTTPException(status_code=404, detail="Profile not found")

    payload = nutrition_log.model_dump()
    payload["log_date"] = payload.get("log_date") or today_iso()
    payload["created_at"] = datetime.utcnow().isoformat()

    log = None
    if payload.get("meal_type") != "water":
        log = db.query(models.NutritionLog).filter(
            models.NutritionLog.profile_id == payload["profile_id"],
            models.NutritionLog.log_date == payload["log_date"],
            models.NutritionLog.meal_type == payload.get("meal_type"),
        ).first()

    if log:
        for key, value in payload.items():
            setattr(log, key, value)
    else:
        log = models.NutritionLog(**payload)
        db.add(log)

    db.commit()
    db.refresh(log)

    return log


@app.get("/nutrition-logs/{profile_id}")
def get_nutrition_logs(
    profile_id: int,
    date: str | None = None,
    db: Session = Depends(get_db)
):
    profile = db.query(models.UserProfile).filter(
        models.UserProfile.id == profile_id
    ).first()

    if not profile:
        raise HTTPException(status_code=404, detail="Profile not found")

    targets = build_targets(profile, db)["nutrition_targets"]
    log_date = date or today_iso()
    summary = nutrition_summary_for_date(db, profile_id, log_date, targets)

    return {
        "date": log_date,
        "targets": targets,
        "totals": summary["totals"],
        "metrics": summary["metrics"],
        "logs": summary["logs"],
    }


@app.get("/dashboard-summary/{profile_id}")
def get_dashboard_summary(
    profile_id: int,
    period_days: int = 7,
    db: Session = Depends(get_db)
):
    profile = db.query(models.UserProfile).filter(
        models.UserProfile.id == profile_id
    ).first()

    if not profile:
        raise HTTPException(status_code=404, detail="Profile not found")

    period_days = max(7, min(period_days, 31))
    targets_data = build_targets(profile, db)
    targets = targets_data["nutrition_targets"]
    today = today_iso()

    nutrition_today = nutrition_summary_for_date(db, profile_id, today, targets)
    workout_today = workout_summary_for_date(db, profile_id, today)

    checkins = db.query(models.ProgressCheckIn).filter(
        models.ProgressCheckIn.profile_id == profile_id
    ).order_by(
        models.ProgressCheckIn.id.asc()
    ).all()

    end_date = datetime.utcnow().date()
    start_date = end_date - timedelta(days=period_days - 1)
    date_keys = [
        (start_date + timedelta(days=index)).isoformat()
        for index in range(period_days)
    ]

    weight_by_date = {}
    fallback_index = 0
    for checkin in checkins:
        checkin_date = checkin.checkin_date
        if not checkin_date:
            estimated_date = start_date + timedelta(days=fallback_index)
            checkin_date = estimated_date.isoformat()
            fallback_index += 1
        weight_by_date[checkin_date] = checkin.current_weight

    weight_progress = [
        {
            "date": date_key,
            "weight": weight_by_date.get(date_key),
        }
        for date_key in date_keys
    ]

    combined_progress = []
    for date_key in date_keys:
        nutrition_summary = nutrition_summary_for_date(
            db,
            profile_id,
            date_key,
            targets,
        )
        workout_summary = workout_summary_for_date(db, profile_id, date_key)
        workout_percent = workout_summary["percent"]
        diet_percent = diet_score_from_summary(nutrition_summary, targets)

        combined_progress.append({
            "date": date_key,
            "workout_percent": workout_percent,
            "diet_percent": diet_percent,
            "score": round((workout_percent + diet_percent) / 2),
        })

    return {
        "date": today,
        "period_days": period_days,
        "fitness_report": targets_data["fitness_report"],
        "nutrition_targets": targets,
        "today_summary": {
            **nutrition_today["metrics"],
            "workout": workout_today,
        },
        "weight_progress": weight_progress,
        "combined_progress": combined_progress,
        "explanations": {
            "calories": "Consumed calories logged for today divided by the user's goal calories.",
            "protein": "Logged protein grams divided by the daily protein target.",
            "carbs": "Logged carbohydrate grams divided by the daily carbohydrate target.",
            "fats": "Logged fat grams divided by the daily fat target.",
            "water": "Logged water divided by the target of 35 ml per kg body weight, minimum 2.0 L.",
            "workout": "Completed exercises divided by exercises logged in completed workout sessions for today.",
            "combined_progress": "Average of daily workout completion percent and diet adherence score.",
        },
    }


@app.post("/login", response_model=schemas.TokenResponse)
def login(
    login_data: schemas.LoginRequest,
    db: Session = Depends(get_db)
):
    user = db.query(models.UserProfile).filter(
        models.UserProfile.email == login_data.email
    ).first()

    if not user:
        raise HTTPException(
            status_code=401,
            detail="Invalid email or password"
        )

    password_valid = verify_password(
        login_data.password,
        user.hashed_password
    )

    if not password_valid:
        raise HTTPException(
            status_code=401,
            detail="Invalid email or password"
        )

    access_token = create_access_token(
        data={
            "sub": user.email,
            "user_id": user.id
        }
    )

    return {
        "access_token": access_token,
        "token_type": "bearer"
    }



@app.get("/me")
def get_current_user(
    token: str,
    db: Session = Depends(get_db)
):
    payload = decode_access_token(token)

    if not payload:
        raise HTTPException(
            status_code=401,
            detail="Invalid or expired token"
        )

    user_id = payload.get("user_id")

    user = db.query(models.UserProfile).filter(
        models.UserProfile.id == user_id
    ).first()

    if not user:
        raise HTTPException(
            status_code=404,
            detail="User not found"
        )

    return {
        "id": user.id,
        "name": user.name,
        "email": user.email,
        "goal": user.goal,
        "activity_level": user.activity_level,
        "experience_level": user.experience_level,
        "workout_days": user.workout_days
    }


@app.post("/checkins", response_model=schemas.ProgressCheckInResponse)
def create_progress_checkin(
    checkin: schemas.ProgressCheckInCreate,
    db: Session = Depends(get_db)
):
    profile = db.query(models.UserProfile).filter(
        models.UserProfile.id == checkin.profile_id
    ).first()

    if not profile:
        raise HTTPException(
            status_code=404,
            detail="Profile not found"
        )

    payload = checkin.model_dump()
    payload["checkin_date"] = payload.get("checkin_date") or today_iso()

    new_checkin = models.ProgressCheckIn(**payload)

    db.add(new_checkin)
    db.commit()
    db.refresh(new_checkin)

    return new_checkin


@app.get("/checkins/{profile_id}")
def get_progress_checkins(
    profile_id: int,
    db: Session = Depends(get_db)
):
    checkins = db.query(models.ProgressCheckIn).filter(
        models.ProgressCheckIn.profile_id == profile_id
    ).order_by(
        models.ProgressCheckIn.id.desc()
    ).all()

    return checkins


@app.put(
    "/profiles/{profile_id}",
    response_model=schemas.UserProfileResponse
)
def update_profile(
    profile_id: int,
    profile_update: schemas.UserProfileUpdate,
    db: Session = Depends(get_db)
):
    profile = db.query(
        models.UserProfile
    ).filter(
        models.UserProfile.id == profile_id
    ).first()

    if not profile:
        raise HTTPException(
            status_code=404,
            detail="Profile not found"
        )

    updates = profile_update.model_dump(exclude_unset=True)

    for field in [
        "name",
        "age",
        "gender",
        "height_cm",
        "weight_kg",
        "injuries",
        "workout_days",
    ]:
        if field in updates:
            setattr(profile, field, updates[field])

    if "goal" in updates:
        profile.goal = normalize_goal(updates["goal"])

    if "activity_level" in updates:
        profile.activity_level = normalize_level(updates["activity_level"])

    if "experience_level" in updates:
        profile.experience_level = normalize_level(updates["experience_level"])

    if "diet_preference" in updates:
        profile.diet_preference = normalize_diet_preference(
            updates["diet_preference"]
        )

    db.commit()
    db.refresh(profile)

    return profile


@app.post(
    "/ai-coach",
    response_model=schemas.AICoachResponse
)
def ai_coach(
    request: schemas.AICoachRequest,
    db: Session = Depends(get_db)
):
    profile = db.query(
        models.UserProfile
    ).filter(
        models.UserProfile.id == request.profile_id
    ).first()

    if not profile:
        raise HTTPException(
            status_code=404,
            detail="Profile not found"
        )

    checkins = db.query(
        models.ProgressCheckIn
    ).filter(
        models.ProgressCheckIn.profile_id
        == request.profile_id
    ).all()

    bmr = calculate_bmr(
        profile.weight_kg,
        profile.height_cm,
        profile.age,
        profile.gender
    )

    tdee = calculate_tdee(
        bmr,
        profile.activity_level
    )

    goal_calories = calculate_goal_calories(
        tdee,
        profile.goal
    )

    workout_plan = generate_workout_plan(
        profile.goal,
        profile.experience_level,
        profile.workout_days,
        db
    )

    diet_plan = generate_diet_plan(
        profile.weight_kg,
        profile.goal,
        goal_calories,
        profile.diet_preference,
        profile.gender,
        profile.experience_level,
        db
    )

    answer = generate_coach_response(
        request.question,
        profile,
        checkins,
        request.chat_history,
        db,
    )

    return {
        "answer": answer
    }
