from pydantic import BaseModel, Field


class UserProfileCreate(BaseModel):
    name: str
    email: str
    password: str | None = None
    oauth_token: str | None = None
    age: int
    gender: str
    height_cm: float
    weight_kg: float
    goal: str
    activity_level: str
    diet_preference: str
    injuries: str | None = None
    experience_level: str
    workout_days: int = Field(default=3, ge=3, le=6)


class UserProfileResponse(BaseModel):
    id: int
    name: str
    email: str
    age: int
    gender: str
    height_cm: float
    weight_kg: float
    goal: str
    activity_level: str
    diet_preference: str
    injuries: str | None = None
    experience_level: str
    workout_days: int

    class Config:
        from_attributes = True


class WeeklyCheckInCreate(BaseModel):
    profile_id: int
    current_weight_kg: float
    sleep_hours: float
    energy_level: int
    workout_completion: int
    diet_adherence: int
    notes: str | None = None


class WeeklyCheckInResponse(WeeklyCheckInCreate):
    id: int

    class Config:
        from_attributes = True


class LoginRequest(BaseModel):
    email: str
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str


class EmailRequest(BaseModel):
    email: str


class VerifyEmailRequest(BaseModel):
    token: str


class PasswordResetRequest(BaseModel):
    token: str
    new_password: str


class ChangePasswordRequest(BaseModel):
    current_password: str
    new_password: str


class OAuthStartResponse(BaseModel):
    authorization_url: str


class OAuthRegistrationResponse(BaseModel):
    email: str
    name: str | None = None


class ProgressCheckInCreate(BaseModel):
    profile_id: int
    current_weight: float
    checkin_date: str | None = None
    sleep_hours: float
    energy_level: str
    workout_adherence: int
    diet_adherence: int
    notes: str | None = None


class ProgressCheckInResponse(
    ProgressCheckInCreate
):
    id: int

    class Config:
        from_attributes = True


class UserProfileUpdate(BaseModel):
    name: str | None = None
    age: int | None = None
    gender: str | None = None
    height_cm: float | None = None
    weight_kg: float | None = None
    goal: str | None = None
    activity_level: str | None = None
    diet_preference: str | None = None
    injuries: str | None = None
    experience_level: str | None = None
    workout_days: int | None = Field(
        default=None,
        ge=3,
        le=6,
    )


class ChatMessage(BaseModel):
    role: str
    text: str


class AICoachRequest(BaseModel):
    profile_id: int
    question: str
    chat_history: list[ChatMessage] = []


class AICoachResponse(BaseModel):
    answer: str


class ExerciseLogUpdate(BaseModel):
    completed: bool | None = None
    actual_sets: int | None = None
    actual_reps: str | None = None
    notes: str | None = None


class WorkoutSessionCreate(BaseModel):
    profile_id: int
    workout_day: str
    workout_type: str
    location: str
    workout_date: str | None = None
    exercises: list[dict]


class WorkoutExerciseCompletion(BaseModel):
    name: str
    sets: int | None = None
    reps: str | None = None
    actual_sets: int | None = None
    actual_reps: str | None = None
    completed: bool = False
    notes: str | None = None


class WorkoutDayCompletionCreate(BaseModel):
    profile_id: int
    workout_day: str
    workout_type: str
    location: str
    workout_date: str | None = None
    exercises: list[WorkoutExerciseCompletion]


class NutritionLogCreate(BaseModel):
    profile_id: int
    log_date: str | None = None
    meal_type: str | None = None
    meal_name: str | None = None
    planned_text: str | None = None
    status: str = "taken"
    calories: float = 0
    protein_g: float = 0
    carbs_g: float = 0
    fats_g: float = 0
    water_liters: float = 0


class NutritionLogResponse(NutritionLogCreate):
    id: int
    created_at: str | None = None

    class Config:
        from_attributes = True


class ExerciseLogResponse(BaseModel):
    id: int
    session_id: int
    exercise_name: str
    sets: int | None = None
    reps: str | None = None
    actual_sets: int | None = None
    actual_reps: str | None = None
    completed: int | None = 0
    notes: str | None = None

    class Config:
        from_attributes = True


class WorkoutSessionResponse(BaseModel):
    id: int
    profile_id: int
    workout_day: str | None = None
    workout_type: str | None = None
    location: str | None = None
    status: str | None = None
    workout_date: str | None = None
    started_at: str | None = None
    completed_at: str | None = None
    exercises: list[ExerciseLogResponse] = []

    class Config:
        from_attributes = True
