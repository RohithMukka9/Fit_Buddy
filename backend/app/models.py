from sqlalchemy import (
    Column,
    Integer,
    String,
    Float,
    ForeignKey,
    Text)
from app.database import Base

from sqlalchemy import Column, Integer, String, Float, ForeignKey, Text
class UserProfile(Base):
    __tablename__ = "user_profiles"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, nullable=False)
    email = Column(String, unique=True, nullable=False)
    hashed_password = Column(String, nullable=False)
    email_verified = Column(Integer, nullable=False, default=1)
    auth_provider = Column(String, nullable=False, default="password")
    oauth_subject = Column(String, nullable=True)
    age = Column(Integer, nullable=False)
    gender = Column(String, nullable=False)
    height_cm = Column(Float, nullable=False)
    weight_kg = Column(Float, nullable=False)
    goal = Column(String, nullable=False)
    activity_level = Column(String, nullable=False)
    diet_preference = Column(String, nullable=False)
    injuries = Column(String, nullable=True)
    experience_level = Column(String, nullable=False)
    workout_days = Column(Integer, nullable=False, default=3)


class AuthToken(Base):
    __tablename__ = "auth_tokens"

    id = Column(Integer, primary_key=True, autoincrement=True)
    profile_id = Column(Integer, ForeignKey("user_profiles.id"), nullable=True)
    purpose = Column(String, nullable=False)
    token_hash = Column(String, unique=True, nullable=False, index=True)
    token_metadata = Column(Text, nullable=True)
    expires_at = Column(String, nullable=False)
    used_at = Column(String, nullable=True)
    created_at = Column(String, nullable=False)


class WeeklyCheckIn(Base):
    __tablename__ = "weekly_checkins"

    id = Column(Integer, primary_key=True, index=True)
    profile_id = Column(Integer, nullable=False)

    current_weight_kg = Column(Float, nullable=False)
    sleep_hours = Column(Float, nullable=False)
    energy_level = Column(Integer, nullable=False)
    workout_completion = Column(Integer, nullable=False)
    diet_adherence = Column(Integer, nullable=False)
    notes = Column(String, nullable=True)

class ProgressCheckIn(Base):
    __tablename__ = "progress_checkins"

    id = Column(Integer, primary_key=True, index=True)

    profile_id = Column(
        Integer,
        ForeignKey("user_profiles.id"),
        nullable=False
    )

    current_weight = Column(Float, nullable=False)

    checkin_date = Column(String, nullable=True)

    sleep_hours = Column(Float, nullable=False)

    energy_level = Column(String, nullable=False)

    workout_adherence = Column(Integer, nullable=False)

    diet_adherence = Column(Integer, nullable=False)

    notes = Column(String, nullable=True)


class WorkoutTemplate(Base):
    __tablename__ = "workout_templates"

    template_id = Column(
        String,
        primary_key=True,
        index=True
    )

    goal = Column(String)
    level = Column(String)
    location = Column(String)

    day_number = Column(Integer)

    day_name = Column(String)

    focus = Column(String)

    focus_description = Column(String)

    duration_min = Column(Integer)

    intensity = Column(String)

    notes = Column(Text)



class WorkoutExercise(Base):
    __tablename__ = "workout_exercises"

    id = Column(
        Integer,
        primary_key=True,
        autoincrement=True
    )

    template_id = Column(String)

    sequence = Column(Integer)

    exercise = Column(String)

    equipment_context = Column(String)

    sets = Column(Integer)

    reps_or_duration = Column(String)

    rest_sec = Column(Integer)

    tempo = Column(String)

    coaching_cues = Column(Text)

    alternative_note = Column(Text)

class CalorieScaling(Base):
    __tablename__ = "calorie_scaling"

    id = Column(
        Integer,
        primary_key=True,
        autoincrement=True
    )

    goal = Column(String)
    sex = Column(String)
    level = Column(String)

    kcal_per_kg_day = Column(Float)

    protein_target = Column(String)
    carb_target = Column(String)
    fat_target = Column(String)

    notes = Column(Text)


class DietPlan(Base):
    __tablename__ = "diet_plans"

    diet_id = Column(
        String,
        primary_key=True,
        index=True
    )

    goal = Column(String)
    sex = Column(String)
    level = Column(String)

    diet_variant = Column(String)

    day_number = Column(Integer)
    day_name = Column(String)

    meal = Column(String)

    food_items = Column(Text)

    calories = Column(Integer)

    protein_g = Column(Float)
    carbs_g = Column(Float)
    fat_g = Column(Float)

    notes = Column(Text)


class ExerciseSubstitution(Base):
    __tablename__ = "exercise_substitutions"

    id = Column(
        Integer,
        primary_key=True,
        autoincrement=True
    )

    original_exercise = Column(String)
    substitute_exercise = Column(String)
    reason = Column(Text)
    equipment_needed = Column(String)
    difficulty_level = Column(String)
    notes = Column(Text)


class InjuryAlternative(Base):
    __tablename__ = "injury_alternatives"

    id = Column(Integer, primary_key=True, autoincrement=True)
    injury_type = Column(String)
    avoid_exercise = Column(String)
    recommended_alternative = Column(String)
    reason = Column(Text)
    safety_note = Column(Text)


class AIRule(Base):
    __tablename__ = "ai_rules"

    id = Column(Integer, primary_key=True, autoincrement=True)
    rule_category = Column(String)
    condition = Column(Text)
    recommendation = Column(Text)
    priority = Column(String)
    


class WorkoutSession(Base):
    __tablename__ = "workout_sessions"

    id = Column(Integer, primary_key=True, autoincrement=True)
    profile_id = Column(Integer, ForeignKey("user_profiles.id"), nullable=False)
    workout_day = Column(String)
    workout_type = Column(String)
    location = Column(String)
    status = Column(String, default="started")
    workout_date = Column(String)
    started_at = Column(String)
    completed_at = Column(String)


class ExerciseLog(Base):
    __tablename__ = "exercise_logs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    session_id = Column(Integer, ForeignKey("workout_sessions.id"), nullable=False)
    exercise_name = Column(String)
    sets = Column(Integer)
    reps = Column(String)
    actual_sets = Column(Integer)
    actual_reps = Column(String)
    completed = Column(Integer, default=0)
    notes = Column(Text)


class NutritionLog(Base):
    __tablename__ = "nutrition_logs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    profile_id = Column(Integer, ForeignKey("user_profiles.id"), nullable=False)
    log_date = Column(String, nullable=False)
    meal_type = Column(String)
    meal_name = Column(String)
    planned_text = Column(Text)
    status = Column(String, default="taken")
    calories = Column(Float, default=0)
    protein_g = Column(Float, default=0)
    carbs_g = Column(Float, default=0)
    fats_g = Column(Float, default=0)
    water_liters = Column(Float, default=0)
    created_at = Column(String)


class WearableConnection(Base):
    __tablename__ = "wearable_connections"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("user_profiles.id"), nullable=False)
    provider = Column(String, nullable=False)
    access_token_encrypted = Column(Text, nullable=False)
    refresh_token_encrypted = Column(Text, nullable=True)
    expires_at = Column(String, nullable=True)
    scopes = Column(Text, nullable=True)
    connected_at = Column(String, nullable=False)
    last_synced_at = Column(String, nullable=True)


class WearableDailyMetric(Base):
    __tablename__ = "wearable_daily_metrics"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("user_profiles.id"), nullable=False)
    provider = Column(String, nullable=False)
    date = Column(String, nullable=False)
    sleep_minutes = Column(Float, nullable=True)
    sleep_score = Column(Float, nullable=True)
    recovery_score = Column(Float, nullable=True)
    hrv = Column(Float, nullable=True)
    resting_hr = Column(Float, nullable=True)
    strain = Column(Float, nullable=True)
    steps = Column(Integer, nullable=True)
    calories_burned = Column(Float, nullable=True)
    active_minutes = Column(Float, nullable=True)
    weight_kg = Column(Float, nullable=True)
    source_payload = Column(Text, nullable=True)
    synced_at = Column(String, nullable=False)


class WearableWorkout(Base):
    __tablename__ = "wearable_workouts"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("user_profiles.id"), nullable=False)
    provider = Column(String, nullable=False)
    provider_workout_id = Column(String, nullable=False)
    workout_type = Column(String, nullable=True)
    started_at = Column(String, nullable=True)
    ended_at = Column(String, nullable=True)
    duration_minutes = Column(Float, nullable=True)
    calories = Column(Float, nullable=True)
    avg_hr = Column(Float, nullable=True)
    max_hr = Column(Float, nullable=True)
    strain = Column(Float, nullable=True)
    matched_fitbuddy_session_id = Column(
        Integer,
        ForeignKey("workout_sessions.id"),
        nullable=True,
    )
    source_payload = Column(Text, nullable=True)
    synced_at = Column(String, nullable=False)


class ReadinessScore(Base):
    __tablename__ = "readiness_scores"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("user_profiles.id"), nullable=False)
    date = Column(String, nullable=False)
    readiness_status = Column(String, nullable=False)
    readiness_score = Column(Float, nullable=True)
    main_reason = Column(Text, nullable=True)
    workout_adjustment = Column(Text, nullable=True)
    diet_adjustment = Column(Text, nullable=True)
    created_at = Column(String, nullable=False)



