import csv
import io
import json
import logging
import os
import re
import zipfile
from urllib.parse import urlencode

import requests
from fastapi import FastAPI, Depends, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import JSONResponse, RedirectResponse
from sqlalchemy.orm import Session
from sqlalchemy import inspect, text, update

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
    decode_access_token,
    expires_at_iso,
    generate_secure_token,
    hash_secure_token,
    utcnow,
    utcnow_iso,
)
from app.services.email_service import frontend_url, send_auth_email
from app.services.wearable_service import (
    PROVIDERS,
    FITBIT_PROVIDER,
    WearableConfigError,
    WearableProviderError,
    active_provider,
    decrypt_token,
    encrypt_token,
    generate_oauth_state,
    latest_wearable_summary,
    lock_profile,
    serialize_daily_metric,
    serialize_workout,
    token_cipher,
    upsert_wearable_connection,
)
from app.services.oura import PROVIDER as OURA_PROVIDER
from app.services.wearable_http import WearablePermissionError, WearableRateLimitError

OURA_DELETION_PURPOSE = "oura_deletion"

Base.metadata.create_all(bind=engine)

def ensure_schema_columns():
    column_specs = {
        "user_profiles": {
            "email_verified": "INTEGER DEFAULT 1",
            "auth_provider": "VARCHAR DEFAULT 'password'",
            "oauth_subject": "VARCHAR",
        },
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
        "wearable_workouts": {
            "matched_fitbuddy_session_id": "INTEGER",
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

class RedactIntegrationQueries(logging.Filter):
    def filter(self, record):
        # Uvicorn's access logger puts the full path with query in argument 3.
        if isinstance(record.args, tuple) and len(record.args) == 5:
            path = record.args[2]
            if isinstance(path, str) and (path.startswith("/integrations/") or path.startswith("/me?")):
                record.args = (*record.args[:2], path.partition("?")[0], *record.args[3:])
        return True


logging.getLogger("uvicorn.access").addFilter(RedactIntegrationQueries())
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


def create_auth_token(
    db,
    purpose,
    profile_id=None,
    expires_minutes=30,
    metadata=None,
    raw_token=None,
):
    token = raw_token or generate_secure_token()
    auth_token = models.AuthToken(
        profile_id=profile_id,
        purpose=purpose,
        token_hash=hash_secure_token(token),
        token_metadata=json.dumps(metadata or {}),
        expires_at=expires_at_iso(expires_minutes),
        created_at=utcnow_iso(),
    )
    db.add(auth_token)
    db.commit()
    return token


def get_valid_auth_token(db, token, purpose):
    if not token:
        return None

    auth_token = db.query(models.AuthToken).filter(
        models.AuthToken.token_hash == hash_secure_token(token),
        models.AuthToken.purpose == purpose,
        models.AuthToken.used_at.is_(None),
    ).first()

    if not auth_token:
        return None

    try:
        expires_at = datetime.fromisoformat(auth_token.expires_at)
    except (TypeError, ValueError):
        return None

    if expires_at < utcnow():
        return None

    return auth_token


def consume_auth_token(db, auth_token):
    auth_token.used_at = utcnow_iso()
    db.commit()


def token_metadata(auth_token):
    if not auth_token or not auth_token.token_metadata:
        return {}

    try:
        return json.loads(auth_token.token_metadata)
    except json.JSONDecodeError:
        return {}


def send_verification_email(db, profile):
    token = create_auth_token(
        db,
        purpose="email_verification",
        profile_id=profile.id,
        expires_minutes=60 * 24,
    )
    link = frontend_url(f"/verify-email?token={token}")
    body = (
        f"Hi {profile.name},\n\n"
        "Welcome to Fit Buddy. Verify your email to activate your account:\n\n"
        f"{link}\n\n"
        "This link expires in 24 hours."
    )
    send_auth_email(profile.email, "Verify your Fit Buddy email", body)


def send_password_reset_email(db, profile):
    token = create_auth_token(
        db,
        purpose="password_reset",
        profile_id=profile.id,
        expires_minutes=30,
    )
    link = frontend_url(f"/reset-password?token={token}")
    body = (
        f"Hi {profile.name},\n\n"
        "Use this secure link to reset your Fit Buddy password:\n\n"
        f"{link}\n\n"
        "This link expires in 30 minutes. If you did not request it, ignore this email."
    )
    send_auth_email(profile.email, "Reset your Fit Buddy password", body)


def frontend_redirect(path):
    return RedirectResponse(url=frontend_url(path), status_code=302)


def request_token(request):
    authorization = request.headers.get("authorization") or ""
    if authorization.lower().startswith("bearer "):
        return authorization.split(" ", 1)[1].strip()

    if request.url.path.startswith("/integrations/"):
        # Keep legacy navigation links for the two original providers.
        if request.method != "GET" or request.url.path not in (
            "/integrations/whoop/connect", "/integrations/fitbit/connect",
        ):
            return None
    return request.query_params.get("token")


def current_profile_from_request(request, db):
    token = request_token(request)
    payload = decode_access_token(token) if token else None

    if not payload:
        raise HTTPException(
            status_code=401,
            detail="Invalid or expired token",
        )

    user_id = payload.get("user_id")
    profile = db.query(models.UserProfile).filter(
        models.UserProfile.id == user_id
    ).first()

    if not profile:
        raise HTTPException(
            status_code=404,
            detail="User not found",
        )

    return profile


def integration_redirect(provider, status, reason=None):
    params = {
        "integration": provider,
        "status": status,
    }

    if reason:
        params["reason"] = reason

    response = frontend_redirect(f"/profile?{urlencode(params)}")
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["Cache-Control"] = "no-store"
    return response


def today_iso():
    return utcnow().date().isoformat()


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


def provider_label(provider):
    if provider == FITBIT_PROVIDER:
        return "Fitbit via Google Health"
    return PROVIDERS[provider].label if provider in PROVIDERS else provider or "Wearable"


def safe_float(value):
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def latest_metric_for_user(db, profile_id):
    # Use the same active provider for the dashboard and workout plan.
    provider = active_provider(db, profile_id)
    if not provider:
        return None
    daily = db.query(models.WearableDailyMetric).filter(
        models.WearableDailyMetric.user_id == profile_id,
        models.WearableDailyMetric.provider == provider,
    ).order_by(
        models.WearableDailyMetric.date.desc(),
        models.WearableDailyMetric.id.desc(),
    )
    return daily.first()


def wearable_metric_baselines(db, profile_id, before_date, provider):
    metrics = db.query(models.WearableDailyMetric).filter(
        models.WearableDailyMetric.user_id == profile_id,
        models.WearableDailyMetric.date < before_date,
        models.WearableDailyMetric.provider == provider,
    ).order_by(
        models.WearableDailyMetric.date.desc(),
    ).limit(14).all()

    def average(field):
        values = [
            safe_float(getattr(metric, field, None))
            for metric in metrics
            if safe_float(getattr(metric, field, None)) is not None
        ]
        return round(sum(values) / len(values), 1) if values else None

    return {
        "hrv": average("hrv"),
        "resting_hr": average("resting_hr"),
        "strain": average("strain"),
        "sleep_minutes": average("sleep_minutes"),
    }


def readiness_label(status):
    return {
        "green": "Green Day",
        "yellow": "Yellow Day",
        "red": "Red Day",
    }.get(status, None)


def calculate_readiness_from_metric(db, profile_id, metric):
    if not metric:
        return {
            "connected": False,
            "readiness_status": None,
            "readiness_label": None,
            "readiness_score": None,
            "main_reason": "Sync wearable sleep or recovery data for training guidance.",
            "workout_adjustment": "Follow the planned workout until wearable readiness is available.",
            "diet_adjustment": "Keep today close to your planned calories, protein, and hydration targets.",
            "signals": {},
        }

    sleep_minutes = safe_float(metric.sleep_minutes)
    recovery = safe_float(metric.recovery_score)
    strain = safe_float(metric.strain)
    resting_hr = safe_float(metric.resting_hr)
    hrv = safe_float(metric.hrv)
    baselines = wearable_metric_baselines(db, profile_id, metric.date, metric.provider)
    signals = {
        "date": metric.date,
        "provider": metric.provider,
        "sleep_minutes": sleep_minutes,
        "recovery_score": recovery,
        "strain": strain,
        "resting_hr": resting_hr,
        "hrv": hrv,
        "baseline_hrv": baselines["hrv"],
        "baseline_resting_hr": baselines["resting_hr"],
        "baseline_strain": baselines["strain"],
    }
    score_parts = []
    reasons = []
    red_flags = []
    yellow_flags = []

    if recovery is not None:
        score_parts.append(recovery)
        if recovery < 34:
            red_flags.append("very low recovery")
        elif recovery < 67:
            yellow_flags.append("moderate recovery")
        else:
            reasons.append("recovery is strong")

    if sleep_minutes is not None:
        sleep_hours = sleep_minutes / 60
        sleep_score = clamp_percent((sleep_minutes / 480) * 100)
        score_parts.append(sleep_score)
        if sleep_minutes < 330:
            red_flags.append(f"low sleep ({sleep_hours:.1f}h)")
        elif sleep_minutes < 420:
            yellow_flags.append(f"short sleep ({sleep_hours:.1f}h)")
        else:
            reasons.append(f"sleep is {sleep_hours:.1f}h")

    if strain is not None and strain >= 17:
        yellow_flags.append("high recent strain")
        score_parts.append(55)
    elif strain is not None:
        reasons.append(f"strain is {strain:g}")

    if resting_hr is not None and baselines["resting_hr"]:
        if resting_hr >= baselines["resting_hr"] + 7:
            yellow_flags.append("resting heart rate is elevated")
            score_parts.append(55)

    if hrv is not None and baselines["hrv"]:
        if hrv <= baselines["hrv"] * 0.85:
            yellow_flags.append("HRV is below baseline")
            score_parts.append(55)
        else:
            reasons.append("HRV is near baseline")

    if red_flags:
        status = "red"
        readiness_score = min(round(sum(score_parts) / len(score_parts)), 33) if score_parts else 25
        workout_adjustment = "Switch to recovery mode: mobility, stretching, walking, or light cardio. Avoid hard sets today."
        diet_adjustment = "Keep protein high, hydrate, and avoid aggressive calorie cuts while recovery is low."
        main_reason = "; ".join(red_flags)
    elif yellow_flags:
        status = "yellow"
        readiness_score = min(round(sum(score_parts) / len(score_parts)), 66) if score_parts else 55
        workout_adjustment = "Reduce workout volume by 15-25%, avoid max-effort sets, and stop if form drops."
        diet_adjustment = "Stay close to planned calories, prioritize protein and fluids, and add carbs around training if needed."
        main_reason = "; ".join(yellow_flags)
    else:
        status = "green"
        readiness_score = max(round(sum(score_parts) / len(score_parts)), 67) if score_parts else 75
        workout_adjustment = "Train normally. Keep planned intensity and focus on clean execution."
        diet_adjustment = "Follow the planned meal targets and fuel around the workout."
        main_reason = "; ".join(reasons) if reasons else "Available wearable signals look stable."

    return {
        "connected": True,
        "provider": metric.provider,
        "label": provider_label(metric.provider),
        "date": metric.date,
        "readiness_status": status,
        "readiness_label": readiness_label(status),
        "readiness_score": readiness_score,
        "main_reason": main_reason,
        "workout_adjustment": workout_adjustment,
        "diet_adjustment": diet_adjustment,
        "signals": signals,
    }


def upsert_readiness_score(db, profile_id, readiness):
    if not readiness.get("connected") or not readiness.get("readiness_status"):
        return None

    score_date = readiness.get("date") or today_iso()
    stored = db.query(models.ReadinessScore).filter(
        models.ReadinessScore.user_id == profile_id,
        models.ReadinessScore.date == score_date,
    ).first()

    if not stored:
        stored = models.ReadinessScore(
            user_id=profile_id,
            date=score_date,
            readiness_status=readiness["readiness_status"],
            created_at=utcnow_iso(),
        )
        db.add(stored)

    stored.readiness_status = readiness["readiness_status"]
    stored.readiness_score = readiness.get("readiness_score")
    stored.main_reason = readiness.get("main_reason")
    stored.workout_adjustment = readiness.get("workout_adjustment")
    stored.diet_adjustment = readiness.get("diet_adjustment")
    db.commit()
    return stored


def build_readiness_summary(db, profile_id):
    metric = latest_metric_for_user(db, profile_id)
    readiness = calculate_readiness_from_metric(db, profile_id, metric)
    upsert_readiness_score(db, profile_id, readiness)
    return readiness


def build_adaptive_workout_metadata(readiness):
    status = readiness.get("readiness_status")

    if status == "red":
        return {
            "applied": True,
            "readiness_status": status,
            "readiness_label": readiness.get("readiness_label"),
            "readiness_score": readiness.get("readiness_score"),
            "volume_adjustment_percent": -60,
            "intensity_note": "Recovery mode: mobility, stretching, easy walking, or light cardio only.",
            "reason": readiness.get("main_reason"),
            "recovery_workout": {
                "type": "Recovery / Mobility",
                "duration_min": 30,
                "exercises": [
                    {"name": "Easy walk", "sets": 1, "reps": "10-15 min", "notes": "Keep nasal-breathing pace."},
                    {"name": "Full-body mobility flow", "sets": 2, "reps": "6-8 min", "notes": "Move slowly and pain-free."},
                    {"name": "Hip flexor stretch", "sets": 2, "reps": "45 sec/side", "notes": "No aggressive stretching."},
                    {"name": "Thoracic rotations", "sets": 2, "reps": "8/side", "notes": "Smooth controlled reps."},
                    {"name": "Box breathing", "sets": 1, "reps": "4 min", "notes": "Downshift after movement."},
                ],
            },
        }

    if status == "yellow":
        return {
            "applied": True,
            "readiness_status": status,
            "readiness_label": readiness.get("readiness_label"),
            "readiness_score": readiness.get("readiness_score"),
            "volume_adjustment_percent": -20,
            "intensity_note": "Reduce sets or load by 15-25%, avoid max-effort sets, and keep 2-3 reps in reserve.",
            "reason": readiness.get("main_reason"),
        }

    if status == "green":
        return {
            "applied": True,
            "readiness_status": status,
            "readiness_label": readiness.get("readiness_label"),
            "readiness_score": readiness.get("readiness_score"),
            "volume_adjustment_percent": 0,
            "intensity_note": "Train normally. The planned workout is appropriate today.",
            "reason": readiness.get("main_reason"),
        }

    return {
        "applied": False,
        "readiness_status": None,
        "readiness_label": None,
        "readiness_score": None,
        "volume_adjustment_percent": 0,
        "intensity_note": "Connect and sync a wearable to unlock adaptive workout guidance.",
        "reason": readiness.get("main_reason") or "No synced wearable data yet.",
    }


def parse_datetime(value):
    if not value:
        return None

    try:
        return datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return None


def workout_type_matches(wearable_type, planned_type):
    wearable = str(wearable_type or "").lower()
    planned = str(planned_type or "").lower()

    if not wearable or not planned:
        return True

    strength_words = ["strength", "weight", "lifting", "workout", "training"]
    cardio_words = ["cardio", "run", "cycle", "bike", "walk", "hiit", "interval"]

    if any(word in wearable for word in strength_words) and any(
        word in planned for word in ["push", "pull", "legs", "full", "strength", "body"]
    ):
        return True

    if any(word in wearable for word in cardio_words) and any(
        word in planned for word in ["cardio", "hiit", "endurance", "conditioning"]
    ):
        return True

    return False


def next_uncompleted_workout_day(db, profile_id, workout_plan, workout_date):
    schedule = workout_plan.get("weekly_schedule") or []
    if not schedule:
        return None

    completed = {
        session.workout_day
        for session in db.query(models.WorkoutSession).filter(
            models.WorkoutSession.profile_id == profile_id,
            models.WorkoutSession.status == "completed",
        ).all()
    }

    today_session = db.query(models.WorkoutSession).filter(
        models.WorkoutSession.profile_id == profile_id,
        models.WorkoutSession.workout_date == workout_date,
        models.WorkoutSession.status == "completed",
    ).first()
    if today_session:
        return None

    for day in schedule:
        if day.get("day") not in completed:
            return day

    return None


def auto_match_wearable_workouts(db, profile, workout_plan):
    lock_profile(db, profile.id)
    today = today_iso()
    next_day = next_uncompleted_workout_day(db, profile.id, workout_plan, today)
    unmatched = db.query(models.WearableWorkout).filter(
        models.WearableWorkout.user_id == profile.id,
        models.WearableWorkout.provider != OURA_PROVIDER,
        models.WearableWorkout.provider.in_(
            db.query(models.WearableConnection.provider).filter_by(user_id=profile.id)
        ),
        models.WearableWorkout.matched_fitbuddy_session_id.is_(None),
    ).order_by(
        models.WearableWorkout.started_at.desc(),
    ).limit(10).all()
    detected = []
    auto_completed = []

    for wearable_workout in unmatched:
        started = parse_datetime(wearable_workout.started_at)
        workout_date = started.date().isoformat() if started else today
        is_today = workout_date == today
        duration = safe_float(wearable_workout.duration_minutes) or 0
        calories = safe_float(wearable_workout.calories) or 0
        confidence = "low"
        reasons = []

        if is_today:
            reasons.append("detected today")
        if duration >= 30:
            reasons.append(f"{round(duration)} min duration")
        if calories >= 120:
            reasons.append(f"{round(calories)} kcal")
        if next_day and workout_type_matches(wearable_workout.workout_type, next_day.get("type")):
            reasons.append("matches planned training type")

        if is_today and duration >= 30 and next_day:
            confidence = "high" if workout_type_matches(wearable_workout.workout_type, next_day.get("type")) else "medium"
        elif is_today and duration >= 20:
            confidence = "medium"

        item = {
            "provider": wearable_workout.provider,
            "workout_type": wearable_workout.workout_type,
            "started_at": wearable_workout.started_at,
            "duration_minutes": wearable_workout.duration_minutes,
            "calories": wearable_workout.calories,
            "avg_hr": wearable_workout.avg_hr,
            "confidence": confidence,
            "reason": ", ".join(reasons) or "wearable workout detected",
        }

        if confidence == "high" and next_day:
            exercises = next_day.get("exercises") or []
            session = models.WorkoutSession(
                profile_id=profile.id,
                workout_day=next_day.get("day") or "Wearable Workout",
                workout_type=next_day.get("type") or wearable_workout.workout_type or "Workout",
                location="Wearable",
                status="completed",
                workout_date=workout_date,
                started_at=wearable_workout.started_at,
                completed_at=wearable_workout.ended_at or utcnow_iso(),
            )
            db.add(session)
            db.flush()

            for exercise in exercises:
                db.add(models.ExerciseLog(
                    session_id=session.id,
                    exercise_name=exercise.get("name"),
                    sets=int(exercise.get("sets") or 0),
                    reps=str(exercise.get("reps") or ""),
                    actual_sets=int(exercise.get("sets") or 0),
                    actual_reps=str(exercise.get("reps") or ""),
                    completed=1,
                    notes=(
                        f"Auto-completed from {provider_label(wearable_workout.provider)} "
                        f"workout: {round(duration)} min, {round(calories)} kcal."
                    ),
                ))

            wearable_workout.matched_fitbuddy_session_id = session.id
            db.commit()
            item["matched_fitbuddy_session_id"] = session.id
            auto_completed.append(item)
            next_day = None
        else:
            detected.append(item)

    return {
        "auto_completed": auto_completed,
        "pending_confirmation": detected,
        "auto_completed_count": len(auto_completed),
        "pending_count": len(detected),
    }


def build_adaptive_diet_metadata(profile, targets, wearable_summary):
    base_calories = int(round(targets.get("calories") or 0))
    base_carbs = safe_float(targets.get("carbs_g")) or 0
    protein = safe_float(targets.get("protein_g")) or 0
    fats = safe_float(targets.get("fats_g")) or 0
    calories_burned = safe_float(wearable_summary.get("calories_burned")) or 0
    active_minutes = safe_float(wearable_summary.get("active_minutes")) or 0
    steps = safe_float(wearable_summary.get("steps")) or 0
    workout_calories = safe_float((wearable_summary.get("latest_workout") or {}).get("calories")) or 0
    readiness = wearable_summary.get("readiness") or {}
    status = readiness.get("readiness_status")
    goal = str(profile.goal or "").lower()
    adjustment = 0
    reasons = []

    activity_score = 0
    if steps >= 10000:
        activity_score += 1
        reasons.append("high step count")
    if active_minutes >= 45:
        activity_score += 1
        reasons.append("high active minutes")
    if workout_calories >= 250:
        activity_score += 1
        reasons.append("wearable workout calories")
    elif calories_burned >= 2800:
        activity_score += 1
        reasons.append("higher daily calorie burn")

    if "bodybuilding" in goal or "muscle" in goal:
        adjustment = 100 + (75 * activity_score)
        if status == "red":
            adjustment = min(adjustment, 100)
            reasons.append("recovery is low, so calories are not pushed aggressively")
    elif "lose" in goal or "weight loss" in goal:
        if activity_score >= 2:
            adjustment = 100
            reasons.append("activity is high enough to support recovery")
        elif status == "red":
            adjustment = 0
            reasons.append("poor recovery, avoid deeper calorie cuts")
        else:
            adjustment = 0
            reasons.append("keep the base deficit and increase walking before cutting more")
    else:
        adjustment = 50 * activity_score
        if status == "red":
            adjustment = min(adjustment, 50)
            reasons.append("recovery is low")

    adjustment = int(max(-100, min(adjustment, 300)))
    final_calories = base_calories + adjustment
    carb_adjustment = round(adjustment / 4, 1)

    return {
        "applied": bool(wearable_summary.get("connected")),
        "base_calories": base_calories,
        "wearable_adjustment": adjustment if wearable_summary.get("connected") else 0,
        "final_calories": final_calories if wearable_summary.get("connected") else base_calories,
        "protein_g": protein,
        "carbs_g": round(max(base_carbs + carb_adjustment, 0), 1)
        if wearable_summary.get("connected")
        else base_carbs,
        "fats_g": fats,
        "reason": "; ".join(reasons) if wearable_summary.get("connected") and reasons else (
            "Connect and sync a wearable to personalize calorie and carb targets."
        ),
    }


def build_dashboard_mode(profile, wearable_summary, adaptive_workout, adaptive_diet):
    goal = str(profile.goal or "").lower()
    readiness_status = wearable_summary.get("readiness_status")
    readiness_label = wearable_summary.get("readiness_label")

    if readiness_status in ["yellow", "red"]:
        mode = "Recovery Priority"
        headline = f"{readiness_label or 'Recovery'} focus"
        reason = wearable_summary.get("recommendation") or adaptive_workout.get("reason")
        priority_cards = ["Readiness", "Sleep", "HRV / Resting HR", "Workout Adjustment", "Hydration"]
    elif "lose" in goal or "weight loss" in goal:
        mode = "Lose Weight"
        headline = "Calories, steps, consistency"
        reason = "Your dashboard prioritizes calorie targets, activity, weight trend, sleep, and adherence."
        priority_cards = ["Calories", "Steps", "Workout Consistency", "Weight Trend", "Sleep"]
    elif "bodybuilding" in goal or "muscle" in goal:
        mode = "Build Muscle"
        headline = "Protein, training, recovery"
        reason = "Your dashboard prioritizes protein, training volume, recovery, sleep, and body-weight trend."
        priority_cards = ["Protein", "Training Volume", "Recovery", "Sleep", "Body Weight"]
    elif "endurance" in goal:
        mode = "Endurance"
        headline = "Activity, recovery, stamina"
        reason = "Your dashboard prioritizes active minutes, steps, sleep, recovery, and workout consistency."
        priority_cards = ["Active Minutes", "Steps", "Sleep", "Recovery", "Workout Consistency"]
    else:
        mode = "General Fitness"
        headline = "Readiness, activity, consistency"
        reason = "Your dashboard prioritizes readiness, steps, active minutes, sleep, and streak."
        priority_cards = ["Readiness", "Steps", "Active Minutes", "Sleep", "Streak"]

    return {
        "mode": mode,
        "headline": headline,
        "reason": reason,
        "priority_cards": priority_cards,
        "readiness_status": readiness_status,
        "adaptive_workout_note": adaptive_workout.get("intensity_note"),
        "adaptive_diet_note": adaptive_diet.get("reason"),
    }


def build_habit_insights(profile, wearable_summary, adaptive_workout, adaptive_diet):
    insights = []
    sleep_minutes = safe_float(wearable_summary.get("sleep_minutes"))
    steps = safe_float(wearable_summary.get("steps"))
    active_minutes = safe_float(wearable_summary.get("active_minutes"))
    recovery = safe_float(wearable_summary.get("recovery_score"))
    readiness_status = wearable_summary.get("readiness_status")

    if not wearable_summary.get("connected"):
        insights.append({
            "title": "Connect a wearable",
            "body": "Sync WHOOP or Fitbit for adaptive guidance. View Oura readings in Profile.",
            "priority": "medium",
            "href": "/profile",
            "icon": "monitor_heart",
        })
        return insights

    if sleep_minutes is not None and sleep_minutes < 420:
        insights.append({
            "title": "Protect sleep tonight",
            "body": f"Latest sleep was {round(sleep_minutes / 60, 1)}h. Keep training controlled and prioritize an earlier wind-down.",
            "priority": "high" if sleep_minutes < 330 else "medium",
            "href": "/checkin",
            "icon": "bedtime",
        })

    if readiness_status == "red":
        insights.append({
            "title": "Recovery mode recommended",
            "body": adaptive_workout.get("intensity_note") or "Switch to mobility, stretching, walking, or light cardio today.",
            "priority": "high",
            "href": "/workouts",
            "icon": "self_improvement",
        })
    elif readiness_status == "yellow":
        insights.append({
            "title": "Reduce training volume",
            "body": adaptive_workout.get("intensity_note") or "Reduce sets or load and avoid max-effort work today.",
            "priority": "medium",
            "href": "/workouts",
            "icon": "fitness_center",
        })

    if steps is not None and steps < 6000:
        insights.append({
            "title": "Add an easy walk",
            "body": "Steps are low today. Add 10-20 minutes of walking before reducing calories further.",
            "priority": "medium",
            "href": "/dashboard",
            "icon": "directions_walk",
        })

    if active_minutes is not None and active_minutes >= 45:
        insights.append({
            "title": "Fuel the activity",
            "body": adaptive_diet.get("reason") or "Activity is high today. Keep protein steady and use carbs around training.",
            "priority": "low",
            "href": "/diet",
            "icon": "restaurant",
        })

    if recovery is not None and recovery >= 67 and readiness_status == "green":
        insights.append({
            "title": "Green light to train",
            "body": "Recovery looks good. Execute the planned session and keep meals close to target.",
            "priority": "low",
            "href": "/workouts",
            "icon": "offline_bolt",
        })

    return insights[:5]


def build_smart_notifications(habit_insights, wearable_workout_detection):
    notifications = []

    for insight in habit_insights:
        if insight.get("priority") in ["high", "medium"]:
            notifications.append(insight)

    auto_count = wearable_workout_detection.get("auto_completed_count", 0)
    pending_count = wearable_workout_detection.get("pending_count", 0)

    if auto_count:
        notifications.insert(0, {
            "title": "Workout auto-completed",
            "body": f"{auto_count} wearable workout matched your Fit Buddy plan.",
            "priority": "medium",
            "href": "/workouts",
            "icon": "sensors",
        })

    if pending_count:
        notifications.append({
            "title": "Detected workout needs review",
            "body": f"{pending_count} wearable workout needs confirmation before it affects progress.",
            "priority": "medium",
            "href": "/workouts",
            "icon": "fact_check",
        })

    return notifications[:6]


def wearable_history(db, profile_id, days=30):
    start_date = (utcnow().date() - timedelta(days=max(days, 1) - 1)).isoformat()
    metrics = db.query(models.WearableDailyMetric).filter(
        models.WearableDailyMetric.user_id == profile_id,
        models.WearableDailyMetric.provider != OURA_PROVIDER,
        models.WearableDailyMetric.date >= start_date,
    ).order_by(
        models.WearableDailyMetric.date.asc(),
        models.WearableDailyMetric.provider.asc(),
    ).all()

    workouts = db.query(models.WearableWorkout).filter(
        models.WearableWorkout.user_id == profile_id,
        models.WearableWorkout.provider != OURA_PROVIDER,
    ).order_by(
        models.WearableWorkout.started_at.desc(),
        models.WearableWorkout.id.desc(),
    ).limit(30).all()

    return {
        "period_days": days,
        "daily_metrics": [serialize_daily_metric(metric) | {
            "provider": metric.provider,
        } for metric in metrics],
        "workouts": [serialize_workout(workout) | {
            "provider": workout.provider,
        } for workout in workouts],
    }


def build_wearable_summary(db, profile_id):
    provider_summaries = []

    for provider in PROVIDERS:
        summary = latest_wearable_summary(db, profile_id, provider)
        summary["provider"] = provider
        summary["label"] = provider_label(provider)
        provider_summaries.append(summary)

    connected_summaries = [
        summary
        for summary in provider_summaries
        if summary.get("connected") and summary["provider"] != OURA_PROVIDER
    ]

    readiness = build_readiness_summary(db, profile_id)

    if not connected_summaries:
        return {
            "connected": False,
            "provider": None,
            "label": None,
            "providers": provider_summaries,
            "latest_metrics": None,
            "latest_workout": None,
            "sleep_minutes": None,
            "recovery_score": None,
            "strain": None,
            "resting_hr": None,
            "steps": None,
            "active_minutes": None,
            "calories_burned": None,
            "readiness_status": readiness.get("readiness_status"),
            "readiness_label": readiness.get("readiness_label"),
            "readiness_score": readiness.get("readiness_score"),
            "readiness": readiness,
            "history": wearable_history(db, profile_id, 30),
            "recommendation": "Connect WHOOP or Fitbit for adaptive guidance. View Oura readings in Profile.",
        }

    selected = sorted(
        connected_summaries,
        key=lambda item: item.get("last_synced_at") or "",
        reverse=True,
    )[0]
    metrics = selected.get("latest_metrics") or {}
    workout = selected.get("latest_workout")
    recommendation_parts = []

    if metrics.get("sleep_minutes"):
        sleep_hours = round(float(metrics["sleep_minutes"]) / 60, 1)
        recommendation_parts.append(f"Latest sleep is {sleep_hours}h")

    if metrics.get("recovery_score") is not None:
        recommendation_parts.append(f"recovery is {round(float(metrics['recovery_score']))}%")

    if metrics.get("strain") is not None:
        recommendation_parts.append(f"strain is {metrics['strain']}")

    if metrics.get("steps") is not None:
        recommendation_parts.append(f"steps are {int(metrics['steps'])}")

    recommendation = (
        f"{provider_label(selected['provider'])} synced. "
        + ", ".join(recommendation_parts)
        + "."
        if recommendation_parts
        else f"{provider_label(selected['provider'])} is connected. Sync recent data to unlock insights."
    )

    return {
        "connected": True,
        "provider": selected["provider"],
        "label": provider_label(selected["provider"]),
        "providers": provider_summaries,
        "last_synced_at": selected.get("last_synced_at"),
        "latest_metrics": metrics or None,
        "latest_workout": workout,
        "sleep_minutes": metrics.get("sleep_minutes"),
        "sleep_score": metrics.get("sleep_score"),
        "recovery_score": metrics.get("recovery_score"),
        "hrv": metrics.get("hrv"),
        "strain": metrics.get("strain"),
        "resting_hr": metrics.get("resting_hr"),
        "steps": metrics.get("steps"),
        "active_minutes": metrics.get("active_minutes"),
        "calories_burned": metrics.get("calories_burned"),
        "weight_kg": metrics.get("weight_kg"),
        "readiness_status": readiness.get("readiness_status"),
        "readiness_label": readiness.get("readiness_label"),
        "readiness_score": readiness.get("readiness_score"),
        "readiness": readiness,
        "history": wearable_history(db, profile_id, 30),
        "recommendation": f"{readiness.get('readiness_label')}: {readiness.get('workout_adjustment')}"
        if readiness.get("readiness_label")
        else recommendation,
    }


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


def serialize_profile(profile):
    return {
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
        "auth_provider": profile.auth_provider,
        "email_verified": profile.email_verified,
    }


def serialize_exercise_log(log):
    return {
        "id": log.id,
        "exercise_name": log.exercise_name,
        "sets": log.sets,
        "reps": log.reps,
        "actual_sets": log.actual_sets,
        "actual_reps": log.actual_reps,
        "completed": log.completed,
        "notes": log.notes,
    }


def serialize_workout_session(session, exercises=None):
    return {
        "id": session.id,
        "workout_day": session.workout_day,
        "workout_type": session.workout_type,
        "location": session.location,
        "status": session.status,
        "workout_date": session.workout_date,
        "started_at": session.started_at,
        "completed_at": session.completed_at,
        "exercises": [serialize_exercise_log(log) for log in exercises or []],
    }


def serialize_nutrition_log(log):
    return {
        "id": log.id,
        "log_date": log.log_date,
        "meal_type": log.meal_type,
        "meal_name": log.meal_name,
        "planned_text": log.planned_text,
        "status": log.status,
        "calories": log.calories,
        "protein_g": log.protein_g,
        "carbs_g": log.carbs_g,
        "fats_g": log.fats_g,
        "water_liters": log.water_liters,
        "created_at": log.created_at,
    }


def serialize_progress_checkin(checkin):
    return {
        "id": checkin.id,
        "checkin_date": checkin.checkin_date,
        "current_weight": checkin.current_weight,
        "sleep_hours": checkin.sleep_hours,
        "energy_level": checkin.energy_level,
        "workout_adherence": checkin.workout_adherence,
        "diet_adherence": checkin.diet_adherence,
        "notes": checkin.notes,
    }


def serialize_readiness_score(score):
    return {
        "id": score.id,
        "date": score.date,
        "readiness_status": score.readiness_status,
        "readiness_score": score.readiness_score,
        "main_reason": score.main_reason,
        "workout_adjustment": score.workout_adjustment,
        "diet_adjustment": score.diet_adjustment,
        "created_at": score.created_at,
    }


def build_user_data_export(db, profile):
    sessions = db.query(models.WorkoutSession).filter(
        models.WorkoutSession.profile_id == profile.id,
    ).order_by(
        models.WorkoutSession.workout_date.desc(),
        models.WorkoutSession.id.desc(),
    ).all()
    exercise_logs = db.query(models.ExerciseLog).join(
        models.WorkoutSession,
        models.ExerciseLog.session_id == models.WorkoutSession.id,
    ).filter(
        models.WorkoutSession.profile_id == profile.id,
    ).all()
    logs_by_session = {}
    for log in exercise_logs:
        logs_by_session.setdefault(log.session_id, []).append(log)

    nutrition_logs = db.query(models.NutritionLog).filter(
        models.NutritionLog.profile_id == profile.id,
    ).order_by(
        models.NutritionLog.log_date.desc(),
        models.NutritionLog.id.desc(),
    ).all()
    checkins = db.query(models.ProgressCheckIn).filter(
        models.ProgressCheckIn.profile_id == profile.id,
    ).order_by(
        models.ProgressCheckIn.checkin_date.desc(),
        models.ProgressCheckIn.id.desc(),
    ).all()
    readiness_scores = db.query(models.ReadinessScore).filter(
        models.ReadinessScore.user_id == profile.id,
    ).order_by(
        models.ReadinessScore.date.desc(),
        models.ReadinessScore.id.desc(),
    ).all()
    targets_data = build_targets(profile, db)
    workout_plan = generate_workout_plan(
        profile.goal,
        profile.experience_level,
        profile.workout_days,
        db,
        "Gym",
    )
    diet_plan = targets_data["diet_plan"]
    wearable_summary = build_wearable_summary(db, profile.id)
    progress_analytics = generate_progress_analytics(profile, checkins)

    return {
        "exported_at": utcnow_iso(),
        "format_version": "1.0",
        "profile": serialize_profile(profile),
        "fitness_report": targets_data["fitness_report"],
        "nutrition_targets": targets_data["nutrition_targets"],
        "workout_plan": workout_plan,
        "diet_plan": diet_plan,
        "workout_sessions": [
            serialize_workout_session(session, logs_by_session.get(session.id, []))
            for session in sessions
        ],
        "nutrition_logs": [serialize_nutrition_log(log) for log in nutrition_logs],
        "checkins": [serialize_progress_checkin(checkin) for checkin in checkins],
        "wearable": wearable_summary,
        "readiness_scores": [
            serialize_readiness_score(score) for score in readiness_scores
        ],
        "progress_analytics": progress_analytics,
        "notes": [
            "This export contains Fit Buddy account, plan, workout, diet, check-in, wearable, readiness, and progress data.",
            "Password hashes, OAuth tokens, and internal auth tokens are intentionally excluded.",
        ],
    }


def normalize_upload_key(value):
    return re.sub(r"[^a-z0-9]+", " ", str(value or "").lower()).strip()


def safe_float(value):
    if value is None:
        return None

    if isinstance(value, (int, float)):
        return float(value)

    text_value = str(value).strip()
    if not text_value or text_value.lower() in {"nan", "none", "null", "--"}:
        return None

    match = re.search(r"-?\d+(\.\d+)?", text_value.replace(",", ""))
    if not match:
        return None

    return float(match.group(0))


def average_metric(values):
    clean_values = [
        value
        for value in values
        if value is not None
    ]

    if not clean_values:
        return None

    return round(sum(clean_values) / len(clean_values), 1)


def row_metric_value(row, aliases):
    normalized_items = [
        (normalize_upload_key(key), value)
        for key, value in row.items()
    ]

    for alias in aliases:
        normalized_alias = normalize_upload_key(alias)
        for key, value in normalized_items:
            if key == normalized_alias or normalized_alias in key:
                parsed_value = safe_float(value)
                if parsed_value is not None:
                    return parsed_value

    return None


def collect_json_records(data):
    if isinstance(data, list):
        records = []
        for item in data:
            records.extend(collect_json_records(item))
        return records

    if isinstance(data, dict):
        if all(
            not isinstance(value, (dict, list))
            for value in data.values()
        ):
            return [data]

        records = []
        for value in data.values():
            records.extend(collect_json_records(value))
        return records

    return []


def parse_csv_upload(content):
    text_content = content.decode("utf-8-sig", errors="ignore")
    reader = csv.DictReader(io.StringIO(text_content))

    return [
        row
        for row in reader
        if any(str(value or "").strip() for value in row.values())
    ]


def parse_json_upload(content):
    try:
        payload = json.loads(content.decode("utf-8-sig", errors="ignore"))
    except json.JSONDecodeError as exc:
        raise ValueError("The JSON export could not be parsed.") from exc

    return collect_json_records(payload)


def parse_whoop_upload(filename, content):
    lower_filename = (filename or "").lower()

    if lower_filename.endswith(".zip"):
        records = []
        with zipfile.ZipFile(io.BytesIO(content)) as archive:
            for member_name in archive.namelist():
                lower_member = member_name.lower()
                if lower_member.endswith("/"):
                    continue

                member_content = archive.read(member_name)
                if lower_member.endswith(".csv"):
                    records.extend(parse_csv_upload(member_content))
                elif lower_member.endswith(".json"):
                    records.extend(parse_json_upload(member_content))

        return records

    if lower_filename.endswith(".json"):
        return parse_json_upload(content)

    return parse_csv_upload(content)


def metric_values(rows, aliases):
    return [
        row_metric_value(row, aliases)
        for row in rows
    ]


def percent_score(value):
    if value is None:
        return None

    return clamp_percent(value)


def whoop_metrics_from_rows(rows):
    recovery_score = percent_score(average_metric(metric_values(rows, [
        "recovery score",
        "recovery %",
        "recovery_score",
        "recovery",
    ])))
    sleep_score = percent_score(average_metric(metric_values(rows, [
        "sleep performance",
        "sleep performance %",
        "sleep score",
        "sleep",
    ])))

    strain_average = average_metric(metric_values(rows, [
        "day strain",
        "strain score",
        "strain",
    ]))
    strain_score = None
    if strain_average is not None:
        strain_score = clamp_percent(
            (strain_average / 21) * 100
            if strain_average <= 21
            else strain_average
        )

    hrv_avg = average_metric(metric_values(rows, [
        "hrv",
        "hrv ms",
        "heart rate variability",
    ]))
    resting_hr_avg = average_metric(metric_values(rows, [
        "resting heart rate",
        "resting hr",
        "rhr",
    ]))

    activity_rows = 0
    for row in rows:
        joined_keys = " ".join(normalize_upload_key(key) for key in row.keys())
        strain_value = row_metric_value(row, ["day strain", "strain score", "strain"])
        has_activity_column = any(
            term in joined_keys
            for term in ["activity", "workout", "sport"]
        )

        if has_activity_column or (strain_value is not None and strain_value > 0):
            activity_rows += 1

    readiness_inputs = [
        score
        for score in [recovery_score, sleep_score, strain_score]
        if score is not None
    ]
    readiness_score = (
        round(sum(readiness_inputs) / len(readiness_inputs))
        if readiness_inputs
        else None
    )

    return {
        "readiness_score": readiness_score,
        "recovery_score": recovery_score,
        "strain_score": strain_score,
        "sleep_score": sleep_score,
        "hrv_avg": hrv_avg,
        "resting_hr_avg": resting_hr_avg,
        "activity_rows_detected": activity_rows,
    }


def fit_buddy_consistency_metrics(db, profile, period_days=30):
    targets = build_targets(profile, db)["nutrition_targets"]
    end_date = datetime.utcnow().date()
    start_date = end_date - timedelta(days=period_days - 1)

    completed_workout_days = 0
    workout_day_scores = []
    diet_day_scores = []
    logged_diet_days = 0

    for index in range(period_days):
        date_key = (start_date + timedelta(days=index)).isoformat()
        workout_summary = workout_summary_for_date(db, profile.id, date_key)

        if workout_summary["planned_exercises"] > 0:
            workout_day_scores.append(workout_summary["percent"])

        if workout_summary["completed_exercises"] > 0:
            completed_workout_days += 1

        nutrition_summary = nutrition_summary_for_date(
            db,
            profile.id,
            date_key,
            targets,
        )

        if nutrition_summary["logs"]:
            logged_diet_days += 1
            diet_day_scores.append(
                diet_score_from_summary(nutrition_summary, targets)
            )

    target_workout_days = max(
        1,
        round((profile.workout_days or 3) * period_days / 7),
    )
    schedule_consistency = clamp_percent(
        (completed_workout_days / target_workout_days) * 100
    )
    exercise_completion_average = average_metric(workout_day_scores) or 0
    workout_consistency = round(
        (schedule_consistency + exercise_completion_average) / 2
        if workout_day_scores
        else schedule_consistency
    )
    diet_consistency = round(average_metric(diet_day_scores) or 0)

    return {
        "workout_consistency": workout_consistency,
        "diet_consistency": diet_consistency,
        "completed_workout_days": completed_workout_days,
        "target_workout_days": target_workout_days,
        "logged_diet_days": logged_diet_days,
    }


def build_whoop_recommendations(whoop, fit_buddy):
    recommendations = []

    if whoop["readiness_score"] is None:
        recommendations.append(
            "No recognized Whoop recovery metrics were found; export daily recovery, sleep, and strain when possible."
        )
    elif whoop["readiness_score"] < 60:
        recommendations.append(
            "Recovery is trending low; reduce training intensity and prioritize sleep before heavy sessions."
        )

    if fit_buddy["workout_consistency"] < 70:
        recommendations.append(
            "Workout consistency can improve; keep checking each completed exercise so progress reflects real work."
        )

    if fit_buddy["diet_consistency"] < 70:
        recommendations.append(
            "Diet adherence is below target; log planned meals or custom intake to make the nutrition score accurate."
        )

    if whoop["sleep_score"] is not None and whoop["sleep_score"] < 75:
        recommendations.append(
            "Sleep is the biggest recovery lever here; aim for a steadier bedtime and complete sleep window."
        )

    if not recommendations:
        recommendations.append(
            "Strong consistency. Keep the plan steady and use recovery dips as a cue to adjust intensity."
        )

    return recommendations


@app.get("/")
def home():
    return {"message": "Virtual Gym Trainer Backend Running"}

@app.post("/profiles", response_model=schemas.UserProfileResponse)
def create_profile(
    profile: schemas.UserProfileCreate,
    db: Session = Depends(get_db)
):
    profile_data = profile.model_dump()

    password = profile_data.pop("password", None)
    oauth_token = profile_data.pop("oauth_token", None)

    existing = db.query(models.UserProfile).filter(
        models.UserProfile.email == profile_data.get("email")
    ).first()
    if existing:
        raise HTTPException(
            status_code=409,
            detail="A profile already exists for this email"
        )

    email_verified = 1
    auth_provider = "password"
    oauth_subject = None

    if oauth_token:
        registration_token = get_valid_auth_token(
            db,
            oauth_token,
            "oauth_registration",
        )
        if not registration_token:
            raise HTTPException(
                status_code=400,
                detail="Invalid or expired OAuth signup token"
            )

        metadata = token_metadata(registration_token)
        oauth_email = metadata.get("email")
        if not oauth_email:
            raise HTTPException(
                status_code=400,
                detail="OAuth signup token is missing email"
            )

        if profile_data.get("email") and profile_data["email"] != oauth_email:
            raise HTTPException(
                status_code=400,
                detail="OAuth email does not match signup email"
            )

        profile_data["email"] = oauth_email
        profile_data["name"] = profile_data.get("name") or metadata.get("name") or oauth_email
        password = generate_secure_token()
        email_verified = 1
        auth_provider = "google"
        oauth_subject = metadata.get("sub")
        consume_auth_token(db, registration_token)

    if not password:
        raise HTTPException(
            status_code=400,
            detail="Password is required"
        )

    hashed_password = hash_password(password)

    profile_data["goal"] = normalize_goal(profile_data.get("goal"))
    profile_data["activity_level"] = normalize_level(profile_data.get("activity_level"))
    profile_data["experience_level"] = normalize_level(profile_data.get("experience_level"))
    profile_data["diet_preference"] = normalize_diet_preference(
        profile_data.get("diet_preference")
    )

    new_profile = models.UserProfile(
        **profile_data,
        hashed_password=hashed_password,
        email_verified=email_verified,
        auth_provider=auth_provider,
        oauth_subject=oauth_subject,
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
    readiness = build_readiness_summary(db, profile_id)
    workout_plan["adaptive_workout"] = build_adaptive_workout_metadata(readiness)
    wearable_workout_detection = auto_match_wearable_workouts(db, profile, workout_plan)

    return {
        "name": profile.name,
        "goal": profile.goal,
        "experience_level": profile.experience_level,
        "workout_plan": workout_plan,
        "wearable_workout_detection": wearable_workout_detection,
        "wearable_summary": build_wearable_summary(db, profile_id),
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
    targets = build_targets(profile, db)["nutrition_targets"]
    wearable_summary = build_wearable_summary(db, profile_id)
    adaptive_diet = build_adaptive_diet_metadata(profile, targets, wearable_summary)
    diet_plan["adaptive_diet"] = adaptive_diet

    return {
        "name": profile.name,
        "goal": profile.goal,
        "diet_preference": profile.diet_preference,
        "diet_plan": diet_plan,
        "adaptive_diet": adaptive_diet,
        "wearable_summary": wearable_summary,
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
    wearable_summary = build_wearable_summary(db, profile_id)
    adaptive_workout = build_adaptive_workout_metadata(
        wearable_summary.get("readiness") or {},
    )
    workout_plan["adaptive_workout"] = adaptive_workout
    wearable_workout_detection = auto_match_wearable_workouts(db, profile, workout_plan)
    targets = build_targets(profile, db)["nutrition_targets"]
    adaptive_diet = build_adaptive_diet_metadata(profile, targets, wearable_summary)
    diet_plan["adaptive_diet"] = adaptive_diet
    dashboard_mode = build_dashboard_mode(
        profile,
        wearable_summary,
        adaptive_workout,
        adaptive_diet,
    )
    habit_insights = build_habit_insights(
        profile,
        wearable_summary,
        adaptive_workout,
        adaptive_diet,
    )
    smart_notifications = build_smart_notifications(
        habit_insights,
        wearable_workout_detection,
    )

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
        "adaptive_workout": adaptive_workout,
        "wearable_workout_detection": wearable_workout_detection,
        "diet_plan": diet_plan,
        "adaptive_diet": adaptive_diet,
        "dashboard_mode": dashboard_mode,
        "habit_insights": habit_insights,
        "smart_notifications": smart_notifications,
        "latest_weekly_checkin": latest_checkin_data,
        "adaptive_recommendations": adaptive_recommendations,
        "progress_analytics": progress_analytics,
        "wearable_summary": wearable_summary,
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
    workout_plan = generate_workout_plan(
        profile.goal,
        profile.experience_level,
        profile.workout_days,
        db,
        "Gym",
    )
    wearable_workout_detection = auto_match_wearable_workouts(db, profile, workout_plan)

    nutrition_today = nutrition_summary_for_date(db, profile_id, today, targets)
    workout_today = workout_summary_for_date(db, profile_id, today)
    wearable_summary = build_wearable_summary(db, profile_id)
    adaptive_workout = build_adaptive_workout_metadata(
        wearable_summary.get("readiness") or {},
    )
    adaptive_diet = build_adaptive_diet_metadata(profile, targets, wearable_summary)
    dashboard_mode = build_dashboard_mode(
        profile,
        wearable_summary,
        adaptive_workout,
        adaptive_diet,
    )
    habit_insights = build_habit_insights(
        profile,
        wearable_summary,
        adaptive_workout,
        adaptive_diet,
    )
    smart_notifications = build_smart_notifications(
        habit_insights,
        wearable_workout_detection,
    )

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
        "wearable_summary": wearable_summary,
        "adaptive_workout": adaptive_workout,
        "wearable_workout_detection": wearable_workout_detection,
        "adaptive_diet": adaptive_diet,
        "dashboard_mode": dashboard_mode,
        "habit_insights": habit_insights,
        "smart_notifications": smart_notifications,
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


@app.get("/integrations/status")
def get_integrations_status(
    request: Request,
    db: Session = Depends(get_db),
):
    profile = current_profile_from_request(request, db)
    return {
        "user_id": profile.id,
        **{
            name: {
                **latest_wearable_summary(db, profile.id, name),
                "configured": provider.configured(),
            }
            for name, provider in PROVIDERS.items()
        },
    }


@app.get("/data-export")
def export_user_data(
    request: Request,
    db: Session = Depends(get_db),
):
    profile = current_profile_from_request(request, db)
    return build_user_data_export(db, profile)


def get_provider(name):
    provider = PROVIDERS.get(name)
    if not provider:
        raise HTTPException(status_code=404, detail="Unknown wearable provider.")
    return provider


def integration_connection(db, user_id, name):
    return db.query(models.WearableConnection).filter_by(user_id=user_id, provider=name).first()


@app.get("/integrations/{name}/connect")
@app.post("/integrations/{name}/connect")
def connect_wearable(name: str, request: Request, db: Session = Depends(get_db)):
    provider = get_provider(name)
    profile = current_profile_from_request(request, db)
    if not provider.configured():
        if request.method == "GET":
            return integration_redirect(name, "error", f"{name}_not_configured")
        raise HTTPException(status_code=503, detail=f"{provider.label} is not configured.")

    state = generate_oauth_state()
    try:
        token_cipher()
        url, verifier = provider.authorize(state)
        metadata = {"provider": name}
        if verifier:
            metadata["verifier"] = encrypt_token(verifier)
    except WearableConfigError:
        raise HTTPException(status_code=503, detail="Wearable configuration unavailable.") from None

    create_auth_token(
        db, purpose=f"{name}_oauth_state", profile_id=profile.id,
        expires_minutes=10, metadata=metadata, raw_token=state,
    )
    headers = {"Cache-Control": "no-store", "Referrer-Policy": "no-referrer"}
    if request.method == "GET":
        return RedirectResponse(url, status_code=302, headers=headers)
    return JSONResponse({"authorization_url": url}, headers=headers)


@app.get("/integrations/{name}/callback")
def wearable_callback(
    name: str,
    code: str | None = None,
    state: str | None = None,
    error: str | None = None,
    db: Session = Depends(get_db),
):
    provider = get_provider(name)
    auth_state = get_valid_auth_token(db, state, f"{name}_oauth_state")
    if not auth_state or not auth_state.profile_id:
        return integration_redirect(name, "error", "invalid_state")

    user_id = auth_state.profile_id
    if name == OURA_PROVIDER:
        # Serialize OAuth completion with deletion so an in-flight callback
        # cannot restore access after the user has opted out.
        lock_profile(db, user_id)
    metadata = token_metadata(auth_state)
    # Claim the state before the exchange, including denials and failed exchanges.
    claimed = db.execute(
        update(models.AuthToken)
        .where(models.AuthToken.id == auth_state.id, models.AuthToken.used_at.is_(None))
        .values(used_at=utcnow_iso(), token_metadata="{}")
    ).rowcount
    if not claimed:
        db.rollback()
        return integration_redirect(name, "error", "invalid_state")
    if error or not code:
        db.commit()
        return integration_redirect(name, "error", "provider_denied")

    try:
        verifier = decrypt_token(metadata.get("verifier"))
        payload = provider.exchange(code, verifier)
        upsert_wearable_connection(db, user_id, name, payload)
    except (WearableConfigError, WearableProviderError):
        db.rollback()
        db.query(models.AuthToken).filter_by(id=auth_state.id, used_at=None).update({
            "used_at": utcnow_iso(), "token_metadata": "{}",
        })
        db.commit()
        return integration_redirect(name, "error", "connection_failed")
    return integration_redirect(name, "connected")


@app.post("/integrations/{name}/sync")
def sync_wearable(name: str, request: Request, db: Session = Depends(get_db)):
    provider = get_provider(name)
    profile = current_profile_from_request(request, db)
    connection = integration_connection(db, profile.id, name)
    if not connection:
        raise HTTPException(status_code=400, detail=f"{provider.label} is not connected")

    try:
        result = provider.sync(db, connection)
    except (WearableConfigError, WearableProviderError) as exc:
        db.rollback()
        status_code = 502
        if isinstance(exc, WearableRateLimitError):
            status_code = 429
        elif isinstance(exc, WearablePermissionError):
            status_code = 403
        raise HTTPException(status_code=status_code, detail=str(exc)) from None

    if name == OURA_PROVIDER:
        return JSONResponse(result, headers={"Cache-Control": "private, no-store"})

    workout_plan = generate_workout_plan(
        profile.goal, profile.experience_level, profile.workout_days, db, "Gym",
    )
    return {
        **result,
        "status": latest_wearable_summary(db, profile.id, name),
        "wearable_workout_detection": auto_match_wearable_workouts(db, profile, workout_plan),
    }


@app.delete("/integrations/{name}")
def disconnect_wearable(name: str, request: Request, db: Session = Depends(get_db)):
    get_provider(name)
    profile = current_profile_from_request(request, db)
    return remove_wearable(db, profile.id, name)


def remove_wearable(db, user_id, name):
    provider = get_provider(name)
    lock_profile(db, user_id)
    connection = integration_connection(db, user_id, name)
    if name == OURA_PROVIDER:
        # Invalidate outstanding authorizations and deletion codes together.
        db.query(models.AuthToken).filter_by(
            profile_id=user_id, used_at=None,
        ).filter(models.AuthToken.purpose.in_(
            (f"{name}_oauth_state", OURA_DELETION_PURPOSE)
        )).update({"used_at": utcnow_iso(), "token_metadata": "{}"})
        # Remove provider-specific records from older local versions on request.
        for model in (models.WearableDailyMetric, models.WearableWorkout):
            db.query(model).filter_by(user_id=user_id, provider=name).delete()
    result = {"provider": name, "connected": False, "message": f"{provider.label} disconnected"}
    if connection:
        if provider.revoke:
            try:
                provider.revoke(decrypt_token(connection.access_token_encrypted))
                result["revoked"] = True
            except (WearableConfigError, WearableProviderError):
                result["revoked"] = False
                result["message"] += " locally. Revoke access in Oura to finish disconnecting."
        db.delete(connection)
    db.commit()
    return result


@app.post("/privacy/oura/request")
def request_oura_deletion(request_data: schemas.EmailRequest, db: Session = Depends(get_db)):
    if not os.getenv("SENDGRID_API_KEY") or not os.getenv("SENDGRID_FROM"):
        raise HTTPException(status_code=503, detail="Email verification is unavailable. Use Profile to disconnect Oura.")
    # Use the same response for unknown accounts, retries and delivery failures.
    response = {"message": "If this address matches a Fit Buddy account, check your email for a code."}
    profile = db.query(models.UserProfile).filter_by(email=request_data.email.strip()).first()
    if not profile:
        return response
    lock_profile(db, profile.id)
    tokens = db.query(models.AuthToken).filter_by(profile_id=profile.id, purpose=OURA_DELETION_PURPOSE)
    if tokens.filter(models.AuthToken.created_at >= (utcnow() - timedelta(minutes=2)).isoformat()).first():
        return response
    tokens.filter_by(used_at=None).update({"used_at": utcnow_iso()})
    code = create_auth_token(db, purpose=OURA_DELETION_PURPOSE, profile_id=profile.id, expires_minutes=15)
    body = (
        "You requested removal of your Oura connection and related data from Fit Buddy. "
        "This does not delete your Fit Buddy account or your Oura account.\n\n"
        "Enter this one-time code on the Fit Buddy privacy page and confirm deletion within 15 minutes.\n\n"
        f"{frontend_url('/privacy#oura-deletion')}\n\n"
        f"{code}\n\n"
        "If you did not request this, ignore this email. Never share this code."
    )
    if not send_auth_email(profile.email, "Confirm Oura data deletion in Fit Buddy", body):
        tokens.filter_by(token_hash=hash_secure_token(code)).delete()
        db.commit()
    return response


@app.post("/privacy/oura/confirm")
def confirm_oura_deletion(request_data: schemas.VerifyEmailRequest, db: Session = Depends(get_db)):
    code = request_data.token.strip()
    token = get_valid_auth_token(db, code, OURA_DELETION_PURPOSE)
    if token and token.profile_id:
        lock_profile(db, token.profile_id)
        # Recheck under the lock in case another request consumed the code.
        token = get_valid_auth_token(db, code, OURA_DELETION_PURPOSE)
    if not token or not token.profile_id:
        raise HTTPException(status_code=400, detail="This code is invalid or expired. Request a new code.")
    return remove_wearable(db, token.profile_id, OURA_PROVIDER)


@app.post("/whoop/analyze")
async def analyze_whoop_export(
    profile_id: int = Form(...),
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    profile = db.query(models.UserProfile).filter(
        models.UserProfile.id == profile_id
    ).first()

    if not profile:
        raise HTTPException(status_code=404, detail="Profile not found")

    content = await file.read()
    if not content:
        raise HTTPException(
            status_code=400,
            detail="Upload a non-empty Whoop export file.",
        )

    try:
        rows = parse_whoop_upload(file.filename or "whoop-export.csv", content)
    except (ValueError, zipfile.BadZipFile) as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc) or "The Whoop export could not be parsed.",
        ) from exc

    if not rows:
        raise HTTPException(
            status_code=400,
            detail="No rows were found in the Whoop export.",
        )

    columns_detected = sorted({
        str(column)
        for row in rows
        for column in row.keys()
        if column
    })
    whoop = whoop_metrics_from_rows(rows)
    fit_buddy = fit_buddy_consistency_metrics(db, profile)
    score_inputs = [
        value
        for value in [
            whoop["readiness_score"],
            fit_buddy["workout_consistency"],
            fit_buddy["diet_consistency"],
        ]
        if value is not None
    ]
    overall_score = (
        round(sum(score_inputs) / len(score_inputs))
        if score_inputs
        else 0
    )

    summary = (
        f"Your 30-day Fit Buddy score is {overall_score}/100. "
        f"Workout consistency is {fit_buddy['workout_consistency']}% and "
        f"diet consistency is {fit_buddy['diet_consistency']}%."
    )

    if whoop["readiness_score"] is not None:
        summary += f" Whoop readiness averaged {whoop['readiness_score']}%."

    return {
        "profile_id": profile.id,
        "period_days": 30,
        "source": {
            "filename": file.filename,
            "rows_analyzed": len(rows),
            "columns_detected": columns_detected[:40],
        },
        "whoop": whoop,
        "fit_buddy": fit_buddy,
        "overall_score": overall_score,
        "summary": summary,
        "recommendations": build_whoop_recommendations(whoop, fit_buddy),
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
def get_current_user(request: Request, db: Session = Depends(get_db)):
    user = current_profile_from_request(request, db)
    return {
        "id": user.id,
        "name": user.name,
        "email": user.email,
        "goal": user.goal,
        "activity_level": user.activity_level,
        "experience_level": user.experience_level,
        "workout_days": user.workout_days
    }


@app.post("/auth/verify-email")
def verify_email(
    request_data: schemas.VerifyEmailRequest,
    db: Session = Depends(get_db),
):
    auth_token = get_valid_auth_token(
        db,
        request_data.token,
        "email_verification",
    )

    if not auth_token:
        raise HTTPException(
            status_code=400,
            detail="Invalid or expired verification link"
        )

    user = db.query(models.UserProfile).filter(
        models.UserProfile.id == auth_token.profile_id
    ).first()

    if not user:
        raise HTTPException(
            status_code=404,
            detail="Profile not found"
        )

    user.email_verified = 1
    consume_auth_token(db, auth_token)
    db.commit()

    return {"message": "Email verified successfully"}


@app.post("/auth/resend-verification")
def resend_verification(
    request_data: schemas.EmailRequest,
    db: Session = Depends(get_db),
):
    return {
        "message": "Email verification is not required for Fit Buddy accounts."
    }


@app.post("/auth/forgot-password")
def forgot_password(
    request_data: schemas.EmailRequest,
    db: Session = Depends(get_db),
):
    print("Forgot password request received")
    user = db.query(models.UserProfile).filter(
        models.UserProfile.email == request_data.email
    ).first()

    if user:
        send_password_reset_email(db, user)

    return {
        "message": "If an account exists for this email, a reset link has been sent."
    }


@app.post("/auth/reset-password")
def reset_password(
    request_data: schemas.PasswordResetRequest,
    db: Session = Depends(get_db),
):
    if len(request_data.new_password) < 8:
        raise HTTPException(
            status_code=400,
            detail="Password must be at least 8 characters"
        )

    auth_token = get_valid_auth_token(
        db,
        request_data.token,
        "password_reset",
    )

    if not auth_token:
        raise HTTPException(
            status_code=400,
            detail="Invalid or expired reset link"
        )

    user = db.query(models.UserProfile).filter(
        models.UserProfile.id == auth_token.profile_id
    ).first()

    if not user:
        raise HTTPException(
            status_code=404,
            detail="Profile not found"
        )

    user.hashed_password = hash_password(request_data.new_password)
    user.email_verified = 1
    consume_auth_token(db, auth_token)
    db.commit()

    return {"message": "Password reset successfully"}


@app.post("/auth/change-password")
def change_password(
    request_data: schemas.ChangePasswordRequest,
    request: Request,
    db: Session = Depends(get_db),
):
    profile = current_profile_from_request(request, db)

    if len(request_data.new_password) < 8:
        raise HTTPException(
            status_code=400,
            detail="Password must be at least 8 characters"
        )

    if not verify_password(
        request_data.current_password,
        profile.hashed_password,
    ):
        raise HTTPException(
            status_code=400,
            detail="Current password is incorrect"
        )

    profile.hashed_password = hash_password(request_data.new_password)
    db.commit()

    return {"message": "Password changed successfully"}


@app.get("/oauth/google/start", response_model=schemas.OAuthStartResponse)
def google_oauth_start(
    request: Request,
    db: Session = Depends(get_db),
):
    client_id = os.getenv("GOOGLE_CLIENT_ID")
    client_secret = os.getenv("GOOGLE_CLIENT_SECRET")

    if not client_id or not client_secret:
        raise HTTPException(
            status_code=503,
            detail="Google OAuth is not configured"
        )

    redirect_uri = os.getenv(
        "GOOGLE_REDIRECT_URI",
        str(request.url_for("google_oauth_callback")),
    )
    state = create_auth_token(
        db,
        purpose="oauth_state",
        expires_minutes=10,
    )

    query = urlencode({
        "client_id": client_id,
        "redirect_uri": redirect_uri,
        "response_type": "code",
        "scope": "openid email profile",
        "state": state,
        "access_type": "offline",
        "prompt": "select_account",
    })

    return {
        "authorization_url": (
            "https://accounts.google.com/o/oauth2/v2/auth?"
            f"{query}"
        )
    }


@app.get("/oauth/google/callback")
def google_oauth_callback(
    request: Request,
    code: str | None = None,
    state: str | None = None,
    db: Session = Depends(get_db),
):
    state_token = get_valid_auth_token(db, state, "oauth_state")
    if not state_token or not code:
        return frontend_redirect("/signin?auth_error=invalid_google_state")

    consume_auth_token(db, state_token)

    client_id = os.getenv("GOOGLE_CLIENT_ID")
    client_secret = os.getenv("GOOGLE_CLIENT_SECRET")
    redirect_uri = os.getenv(
        "GOOGLE_REDIRECT_URI",
        str(request.url_for("google_oauth_callback")),
    )

    if not client_id or not client_secret:
        return frontend_redirect("/signin?auth_error=google_not_configured")

    token_response = requests.post(
        "https://oauth2.googleapis.com/token",
        data={
            "client_id": client_id,
            "client_secret": client_secret,
            "code": code,
            "grant_type": "authorization_code",
            "redirect_uri": redirect_uri,
        },
        timeout=15,
    )

    if not token_response.ok:
        return frontend_redirect("/signin?auth_error=google_token_failed")

    google_token = token_response.json().get("access_token")
    user_response = requests.get(
        "https://www.googleapis.com/oauth2/v3/userinfo",
        headers={"Authorization": f"Bearer {google_token}"},
        timeout=15,
    )

    if not user_response.ok:
        return frontend_redirect("/signin?auth_error=google_profile_failed")

    google_user = user_response.json()
    email = google_user.get("email")
    email_verified = google_user.get("email_verified")
    google_subject = google_user.get("sub")
    name = google_user.get("name")

    if not email or not email_verified:
        return frontend_redirect("/signin?auth_error=google_email_unverified")

    user = db.query(models.UserProfile).filter(
        models.UserProfile.email == email
    ).first()

    if user:
        user.email_verified = 1
        user.oauth_subject = google_subject
        if user.auth_provider == "password":
            user.auth_provider = "password,google"
        db.commit()

        access_token = create_access_token(
            data={
                "sub": user.email,
                "user_id": user.id,
            }
        )
        query = urlencode({
            "token": access_token,
            "profile_id": user.id,
        })
        return frontend_redirect(f"/auth/oauth-callback?{query}")

    registration_token = create_auth_token(
        db,
        purpose="oauth_registration",
        expires_minutes=30,
        metadata={
            "email": email,
            "name": name,
            "sub": google_subject,
        },
    )

    return frontend_redirect(f"/signup?oauth_token={registration_token}")


@app.get(
    "/oauth/registration/{token}",
    response_model=schemas.OAuthRegistrationResponse,
)
def get_oauth_registration(
    token: str,
    db: Session = Depends(get_db),
):
    auth_token = get_valid_auth_token(
        db,
        token,
        "oauth_registration",
    )

    if not auth_token:
        raise HTTPException(
            status_code=404,
            detail="OAuth registration token not found"
        )

    metadata = token_metadata(auth_token)
    return {
        "email": metadata.get("email", ""),
        "name": metadata.get("name"),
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
