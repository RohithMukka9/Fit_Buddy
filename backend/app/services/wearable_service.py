import json
import os
import secrets
from dataclasses import dataclass
from typing import Callable
from datetime import datetime, timedelta, timezone
from urllib.parse import urlencode

from sqlalchemy import select, update
from cryptography.fernet import Fernet, InvalidToken

from app import models
from app.services.auth_service import utcnow_iso
from app.services import oura, wearable_http
from app.services.wearable_http import WearableConfigError, WearableProviderError, required_env


WHOOP_PROVIDER = "whoop"
WHOOP_AUTH_URL = "https://api.prod.whoop.com/oauth/oauth2/auth"
WHOOP_TOKEN_URL = "https://api.prod.whoop.com/oauth/oauth2/token"
WHOOP_API_BASE_URL = "https://api.prod.whoop.com/developer/v2"
WHOOP_SCOPES = [
    "offline",
    "read:recovery",
    "read:cycles",
    "read:workout",
    "read:sleep",
    "read:body_measurement",
]
FITBIT_PROVIDER = "fitbit"
GOOGLE_HEALTH_AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
GOOGLE_HEALTH_TOKEN_URL = "https://oauth2.googleapis.com/token"
GOOGLE_HEALTH_API_BASE_URL = "https://health.googleapis.com/v4"
GOOGLE_HEALTH_SCOPES = [
    "https://www.googleapis.com/auth/googlehealth.activity_and_fitness.readonly",
    "https://www.googleapis.com/auth/googlehealth.health_metrics_and_measurements.readonly",
    "https://www.googleapis.com/auth/googlehealth.profile.readonly",
    "https://www.googleapis.com/auth/googlehealth.sleep.readonly",
]


def now_utc():
    return datetime.now(timezone.utc)


def parse_iso_datetime(value):
    if not value:
        return None

    try:
        return datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return None


def iso_or_none(value):
    if not value:
        return None

    parsed = parse_iso_datetime(value)
    return parsed.isoformat() if parsed else str(value)


def date_from_record(record):
    for key in ["start", "created_at", "updated_at", "end"]:
        parsed = parse_iso_datetime(record.get(key))
        if parsed:
            return parsed.date().isoformat()

    return now_utc().date().isoformat()


def duration_minutes(start, end):
    parsed_start = parse_iso_datetime(start)
    parsed_end = parse_iso_datetime(end)

    if not parsed_start or not parsed_end:
        return None

    return round((parsed_end - parsed_start).total_seconds() / 60, 1)


def safe_number(value):
    if value is None:
        return None

    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def seconds_to_minutes(value):
    number = safe_number(value)
    if number is None:
        return None

    return round(number / 1000 / 60, 1) if number > 10000 else round(number / 60, 1)


def kilojoule_to_calories(value):
    number = safe_number(value)
    if number is None:
        return None

    return round(number * 0.239006, 1)


def whoop_configured():
    return all(
        os.getenv(name)
        for name in [
            "WHOOP_CLIENT_ID",
            "WHOOP_CLIENT_SECRET",
            "WHOOP_REDIRECT_URI",
            "TOKEN_ENCRYPTION_KEY",
        ]
    )


def fitbit_configured():
    return all(
        os.getenv(name)
        for name in [
            "GOOGLE_HEALTH_CLIENT_ID",
            "GOOGLE_HEALTH_CLIENT_SECRET",
            "GOOGLE_HEALTH_REDIRECT_URI",
            "TOKEN_ENCRYPTION_KEY",
        ]
    )


def token_cipher():
    key = os.getenv("TOKEN_ENCRYPTION_KEY")
    if not key:
        raise WearableConfigError("TOKEN_ENCRYPTION_KEY is not configured")

    try:
        return Fernet(key.encode("utf-8"))
    except (ValueError, TypeError) as exc:
        raise WearableConfigError("TOKEN_ENCRYPTION_KEY is invalid") from exc


def encrypt_token(token):
    if not token:
        return None

    return token_cipher().encrypt(token.encode("utf-8")).decode("utf-8")


def decrypt_token(encrypted_token):
    if not encrypted_token:
        return None

    try:
        return token_cipher().decrypt(encrypted_token.encode("utf-8")).decode("utf-8")
    except InvalidToken as exc:
        raise WearableConfigError("Stored wearable token could not be decrypted") from exc


def generate_oauth_state():
    return secrets.token_urlsafe(32)


def whoop_authorization_url(state):
    params = {
        "client_id": required_env("WHOOP_CLIENT_ID"),
        "redirect_uri": required_env("WHOOP_REDIRECT_URI"),
        "response_type": "code",
        "scope": " ".join(WHOOP_SCOPES),
        "state": state,
    }
    return f"{WHOOP_AUTH_URL}?{urlencode(params)}"


def fitbit_authorization_url(state):
    params = {
        "client_id": required_env("GOOGLE_HEALTH_CLIENT_ID"),
        "redirect_uri": required_env("GOOGLE_HEALTH_REDIRECT_URI"),
        "response_type": "code",
        "scope": " ".join(GOOGLE_HEALTH_SCOPES),
        "state": state,
        "access_type": "offline",
        "prompt": "consent",
    }
    return f"{GOOGLE_HEALTH_AUTH_URL}?{urlencode(params)}"


def request_whoop_token(payload):
    data = {
        **payload,
        "client_id": required_env("WHOOP_CLIENT_ID"),
        "client_secret": required_env("WHOOP_CLIENT_SECRET"),
    }

    if payload.get("grant_type") == "authorization_code":
        data["redirect_uri"] = required_env("WHOOP_REDIRECT_URI")

    return wearable_http.request_token(WHOOP_TOKEN_URL, data, "WHOOP")


def exchange_whoop_code(code):
    return request_whoop_token({
        "grant_type": "authorization_code",
        "code": code,
    })


def request_fitbit_token(payload):
    data = {
        **payload,
        "client_id": required_env("GOOGLE_HEALTH_CLIENT_ID"),
        "client_secret": required_env("GOOGLE_HEALTH_CLIENT_SECRET"),
    }

    return wearable_http.request_token(GOOGLE_HEALTH_TOKEN_URL, data, "Google Health")


def exchange_fitbit_code(code):
    return request_fitbit_token({
        "grant_type": "authorization_code",
        "code": code,
        "redirect_uri": required_env("GOOGLE_HEALTH_REDIRECT_URI"),
    })


def token_expiry_iso(token_payload):
    try:
        expires_in = int(token_payload.get("expires_in", 3600))
        if expires_in <= 0:
            raise ValueError
        return (now_utc() + timedelta(seconds=expires_in)).isoformat()
    except (TypeError, ValueError, OverflowError):
        raise WearableProviderError("Invalid wearable token expiry.") from None


def lock_profile(db, user_id):
    # Serialize connection changes and final writes for one user.
    profile = models.UserProfile
    if db.get_bind().dialect.name == "sqlite":
        # SQLite ignores FOR UPDATE. Acquire its write lock before reading.
        db.execute(update(profile).where(profile.id == user_id).values(id=profile.id))
    else:
        db.execute(select(profile.id).where(profile.id == user_id).with_for_update())


def current_connection(db, connection):
    lock_profile(db, connection.user_id)
    connected_at = connection.connected_at
    current = db.get(models.WearableConnection, connection.id, populate_existing=True)
    if current is None or current.connected_at != connected_at:
        raise WearableProviderError("Wearable connection changed during sync. Try again.")
    return current


def upsert_wearable_connection(db, user_id, provider, token_payload, *, refreshing=False):
    if not refreshing:
        lock_profile(db, user_id)
    connection = db.query(models.WearableConnection).filter(
        models.WearableConnection.user_id == user_id,
        models.WearableConnection.provider == provider,
    ).first()

    if not connection:
        if refreshing:
            raise WearableProviderError("Wearable disconnected during refresh.")
        connection = models.WearableConnection(
            user_id=user_id,
            provider=provider,
            connected_at=utcnow_iso(),
            access_token_encrypted="",
        )
        db.add(connection)

    refresh_token = token_payload.get("refresh_token")
    existing_refresh = connection.refresh_token_encrypted if refreshing or provider == FITBIT_PROVIDER else None

    connection.access_token_encrypted = encrypt_token(token_payload.get("access_token"))
    connection.refresh_token_encrypted = (
        encrypt_token(refresh_token)
        if refresh_token
        else existing_refresh
    )
    connection.expires_at = token_expiry_iso(token_payload)
    scopes = token_payload.get("scope")
    if scopes is not None or not refreshing:
        connection.scopes = scopes
    if not refreshing:
        connection.connected_at = utcnow_iso()
        connection.last_synced_at = None
    db.commit()
    db.refresh(connection)
    return connection


def refresh_connection(db, connection):
    # Oura refresh tokens are single-use. Re-read after locking so a concurrent
    # request can reuse the newly rotated credentials.
    previous = connection.access_token_encrypted
    connection = current_connection(db, connection)
    if connection.access_token_encrypted != previous:
        db.commit()
        return connection
    refresh_token = decrypt_token(connection.refresh_token_encrypted)
    if not refresh_token:
        raise WearableProviderError("Missing refresh token. Please reconnect.")
    provider = PROVIDERS[connection.provider]
    payload = provider.refresh(refresh_token)
    return upsert_wearable_connection(
        db, connection.user_id, connection.provider, payload, refreshing=True
    )


def access_token_for_connection(db, connection):
    expires_at = parse_iso_datetime(connection.expires_at)
    if expires_at and expires_at <= now_utc() + timedelta(seconds=60):
        connection = refresh_connection(db, connection)
    return decrypt_token(connection.access_token_encrypted), connection


def provider_request(db, connection, path, *, params=None, payload=None):
    provider = PROVIDERS[connection.provider]
    access_token, connection = access_token_for_connection(db, connection)
    for attempt in range(2):
        response = wearable_http.request(
            "POST" if payload is not None else "GET",
            f"{provider.api_url}{path}",
            headers={**provider.headers, "Authorization": f"Bearer {access_token}"},
            params=params,
            json=payload,
        )
        if response.status_code != 401 or attempt:
            break
        connection = refresh_connection(db, connection)
        access_token = decrypt_token(connection.access_token_encrypted)
    message = f"{provider.label} data request failed. Check access and try again."
    return wearable_http.json_response(response, message), connection


def whoop_get(db, connection, path, params=None):
    return provider_request(db, connection, path, params=params)


def whoop_collection(db, connection, path, params=None):
    records = []
    next_token = None
    seen = set()

    while True:
        request_params = dict(params or {})
        if next_token:
            request_params["nextToken"] = next_token

        payload, connection = whoop_get(db, connection, path, request_params)

        if isinstance(payload, dict):
            records.extend(payload.get("records") or [])
            next_token = payload.get("next_token") or payload.get("nextToken")
        elif isinstance(payload, list):
            records.extend(payload)
            next_token = None
        else:
            next_token = None

        if not next_token:
            return records, connection
        if not isinstance(next_token, str) or next_token in seen:
            raise WearableProviderError("Invalid WHOOP pagination.")
        seen.add(next_token)


def fitbit_get(db, connection, path, params=None):
    return provider_request(db, connection, path, params=params)


def fitbit_post(db, connection, path, payload=None):
    return provider_request(db, connection, path, payload=payload or {})


def score_value(record, *path):
    current = record
    for item in path:
        if not isinstance(current, dict):
            return None
        current = current.get(item)
    return safe_number(current)


def sleep_minutes_from_record(record):
    score = record.get("score") or {}
    stage_summary = score.get("stage_summary") or {}
    values = [
        stage_summary.get("total_light_sleep_time_milli"),
        stage_summary.get("total_slow_wave_sleep_time_milli"),
        stage_summary.get("total_rem_sleep_time_milli"),
    ]
    minutes = [
        seconds_to_minutes(value)
        for value in values
        if value is not None
    ]

    if minutes:
        return round(sum(minutes), 1)

    return duration_minutes(record.get("start"), record.get("end"))


def merge_metric(metrics_by_date, date_key, key, value, source_key, source_value):
    if value is None:
        return

    metric = metrics_by_date.setdefault(date_key, {"source_payload": {}})
    metric[key] = value
    metric["source_payload"][source_key] = source_value


def upsert_daily_metric(db, user_id, provider, date_key, values):
    metric = db.query(models.WearableDailyMetric).filter(
        models.WearableDailyMetric.user_id == user_id,
        models.WearableDailyMetric.provider == provider,
        models.WearableDailyMetric.date == date_key,
    ).first()

    if not metric:
        metric = models.WearableDailyMetric(
            user_id=user_id,
            provider=provider,
            date=date_key,
            synced_at=utcnow_iso(),
        )
        db.add(metric)

    for field in [
        "sleep_minutes",
        "sleep_score",
        "recovery_score",
        "hrv",
        "resting_hr",
        "strain",
        "steps",
        "calories_burned",
        "active_minutes",
        "weight_kg",
    ]:
        if field in values:
            setattr(metric, field, values[field])

    metric.source_payload = json.dumps(values.get("source_payload") or {})
    metric.synced_at = utcnow_iso()
    return metric


def normalize_whoop_workout(workout):
    score = workout.get("score") or {}
    return {
        "provider_workout_id": workout.get("id") or workout.get("workout_id"),
        "workout_type": workout.get("sport_name") or workout.get("sport_id") or "Workout",
        "started_at": workout.get("start"),
        "ended_at": workout.get("end"),
        "duration_minutes": duration_minutes(workout.get("start"), workout.get("end")),
        "calories": kilojoule_to_calories(score.get("kilojoule")),
        "avg_hr": score.get("average_heart_rate"),
        "max_hr": score.get("max_heart_rate"),
        "strain": score.get("strain"),
        "source_payload": workout,
    }


def upsert_workout(db, user_id, provider, workout):
    provider_workout_id = str(workout.get("provider_workout_id") or "")
    if not provider_workout_id:
        return None

    stored = db.query(models.WearableWorkout).filter(
        models.WearableWorkout.user_id == user_id,
        models.WearableWorkout.provider == provider,
        models.WearableWorkout.provider_workout_id == provider_workout_id,
    ).first()

    if not stored:
        stored = models.WearableWorkout(
            user_id=user_id,
            provider=provider,
            provider_workout_id=provider_workout_id,
        )
        db.add(stored)

    stored.workout_type = str(workout.get("workout_type") or "Workout")
    stored.started_at = iso_or_none(workout.get("started_at"))
    stored.ended_at = iso_or_none(workout.get("ended_at"))
    for field in ("duration_minutes", "calories", "avg_hr", "max_hr", "strain"):
        setattr(stored, field, safe_number(workout.get(field)))
    stored.source_payload = json.dumps(workout.get("source_payload", workout))
    stored.synced_at = utcnow_iso()
    return stored


def save_sync(db, connection, metrics, workouts):
    user_id, provider = connection.user_id, connection.provider
    if provider == oura.PROVIDER:
        raise WearableProviderError("Oura data is available for the current view only.")
    current = current_connection(db, connection)
    for day, values in metrics.items():
        upsert_daily_metric(db, user_id, provider, day, values)
    unique_workouts = {
        str(row["provider_workout_id"]): row for row in workouts if row.get("provider_workout_id")
    }
    for row in unique_workouts.values():
        upsert_workout(db, user_id, provider, row)
    current.last_synced_at = utcnow_iso()
    db.commit()
    return {
        "provider": provider,
        "daily_metrics_synced": len(metrics),
        "workouts_synced": len(unique_workouts),
        "last_synced_at": current.last_synced_at,
    }


def active_provider(db, user_id):
    connection = db.query(models.WearableConnection).filter(
        models.WearableConnection.user_id == user_id,
        models.WearableConnection.provider != oura.PROVIDER,
        models.WearableConnection.last_synced_at.is_not(None),
    ).order_by(
        models.WearableConnection.last_synced_at.desc(),
        models.WearableConnection.id.asc(),
    ).first()
    return connection.provider if connection else None


def latest_wearable_summary(db, user_id, provider=WHOOP_PROVIDER):
    connection = db.query(models.WearableConnection).filter(
        models.WearableConnection.user_id == user_id,
        models.WearableConnection.provider == provider,
    ).first()
    if provider == oura.PROVIDER:
        return {
            "connected": connection is not None,
            "provider": provider if connection else None,
            "last_synced_at": None,
            "latest_metrics": None,
            "latest_workout": None,
        }
    daily = db.query(models.WearableDailyMetric).filter(
        models.WearableDailyMetric.user_id == user_id,
        models.WearableDailyMetric.provider == provider,
    ).order_by(models.WearableDailyMetric.date.desc())
    latest_metric = daily.first()
    latest_workout = db.query(models.WearableWorkout).filter(
        models.WearableWorkout.user_id == user_id,
        models.WearableWorkout.provider == provider,
    ).order_by(models.WearableWorkout.started_at.desc()).first()

    return {
        "connected": connection is not None,
        "provider": provider if connection else None,
        "last_synced_at": connection.last_synced_at if connection else None,
        "latest_metrics": serialize_daily_metric(latest_metric),
        "latest_workout": serialize_workout(latest_workout),
    }


def serialize_daily_metric(metric):
    if not metric:
        return None

    return {
        "date": metric.date,
        "sleep_minutes": metric.sleep_minutes,
        "sleep_score": metric.sleep_score,
        "recovery_score": metric.recovery_score,
        "hrv": metric.hrv,
        "resting_hr": metric.resting_hr,
        "strain": metric.strain,
        "steps": metric.steps,
        "calories_burned": metric.calories_burned,
        "active_minutes": metric.active_minutes,
        "weight_kg": metric.weight_kg,
        "synced_at": metric.synced_at,
    }


def serialize_workout(workout):
    if not workout:
        return None

    return {
        "workout_type": workout.workout_type,
        "started_at": workout.started_at,
        "ended_at": workout.ended_at,
        "duration_minutes": workout.duration_minutes,
        "calories": workout.calories,
        "avg_hr": workout.avg_hr,
        "max_hr": workout.max_hr,
        "strain": workout.strain,
        "synced_at": workout.synced_at,
    }


def sync_whoop_data(db, connection):
    end = now_utc()
    start = end - timedelta(days=14)
    params = {
        "start": start.replace(microsecond=0).isoformat().replace("+00:00", "Z"),
        "end": end.replace(microsecond=0).isoformat().replace("+00:00", "Z"),
        "limit": 25,
    }

    cycles, connection = whoop_collection(db, connection, "/cycle", params)
    recoveries, connection = whoop_collection(db, connection, "/recovery", params)
    sleeps, connection = whoop_collection(db, connection, "/activity/sleep", params)
    workouts, connection = whoop_collection(db, connection, "/activity/workout", params)

    try:
        body_measurement, connection = whoop_get(db, connection, "/user/measurement/body")
    except WearableProviderError:
        body_measurement = None

    metrics_by_date = {}
    cycle_date_by_id = {}
    sleep_date_by_id = {}

    for cycle in cycles:
        date_key = date_from_record(cycle)
        cycle_date_by_id[str(cycle.get("id"))] = date_key
        merge_metric(
            metrics_by_date,
            date_key,
            "strain",
            score_value(cycle, "score", "strain"),
            "cycle",
            cycle,
        )
        merge_metric(
            metrics_by_date,
            date_key,
            "calories_burned",
            kilojoule_to_calories(score_value(cycle, "score", "kilojoule")),
            "cycle",
            cycle,
        )

    for sleep in sleeps:
        date_key = date_from_record(sleep)
        sleep_date_by_id[str(sleep.get("id"))] = date_key
        merge_metric(
            metrics_by_date,
            date_key,
            "sleep_minutes",
            sleep_minutes_from_record(sleep),
            "sleep",
            sleep,
        )
        merge_metric(
            metrics_by_date,
            date_key,
            "sleep_score",
            score_value(sleep, "score", "sleep_performance_percentage"),
            "sleep",
            sleep,
        )

    for recovery in recoveries:
        date_key = (
            sleep_date_by_id.get(str(recovery.get("sleep_id")))
            or cycle_date_by_id.get(str(recovery.get("cycle_id")))
            or date_from_record(recovery)
        )
        score = recovery.get("score") or {}
        merge_metric(
            metrics_by_date,
            date_key,
            "recovery_score",
            safe_number(score.get("recovery_score")),
            "recovery",
            recovery,
        )
        merge_metric(
            metrics_by_date,
            date_key,
            "hrv",
            safe_number(score.get("hrv_rmssd_milli")),
            "recovery",
            recovery,
        )
        merge_metric(
            metrics_by_date,
            date_key,
            "resting_hr",
            safe_number(score.get("resting_heart_rate")),
            "recovery",
            recovery,
        )

    if isinstance(body_measurement, dict):
        date_key = now_utc().date().isoformat()
        merge_metric(
            metrics_by_date,
            date_key,
            "weight_kg",
            safe_number(body_measurement.get("weight_kilogram")),
            "body_measurement",
            body_measurement,
        )

    return save_sync(db, connection, metrics_by_date, map(normalize_whoop_workout, workouts))


def civil_date(date_value):
    return {
        "year": date_value.year,
        "month": date_value.month,
        "day": date_value.day,
    }


def first_number(value):
    number = safe_number(value)
    if number is not None:
        return number

    if isinstance(value, dict):
        for item in value.values():
            found = first_number(item)
            if found is not None:
                return found

    if isinstance(value, list):
        for item in value:
            found = first_number(item)
            if found is not None:
                return found

    return None


def nested_value(record, *path):
    current = record
    for item in path:
        if not isinstance(current, dict):
            return None
        current = current.get(item)

    return current


def google_health_rollup_value(payload):
    data_points = (
        payload.get("dataPoints")
        or payload.get("data_points")
        or payload.get("rollupDataPoints")
        or payload.get("rollup_data_points")
        or []
    )

    if isinstance(data_points, dict):
        data_points = [data_points]

    for data_point in data_points:
        value = data_point.get("value") or data_point.get("dataTypeValue") or data_point
        number = first_number(value)
        if number is not None:
            return number

    return first_number(payload)


def google_health_rollup(db, connection, data_type, date_key):
    date_value = datetime.fromisoformat(date_key).date()
    payload = {
        "startTime": {"civilDateTime": {"date": civil_date(date_value)}},
        "endTime": {"civilDateTime": {"date": civil_date(date_value + timedelta(days=1))}},
    }
    return fitbit_post(
        db,
        connection,
        f"/users/me/dataTypes/{data_type}/dataPoints:dailyRollUp",
        payload,
    )


def google_health_list(db, connection, data_type, filter_value, page_size=100):
    path = f"/users/me/dataTypes/{data_type}/dataPoints"
    params = {"filter": filter_value, "pageSize": page_size}
    data_points = []
    seen = set()
    while True:
        payload, connection = fitbit_get(db, connection, path, params)
        data_points.extend(google_health_data_points(payload))
        cursor = payload.get("nextPageToken") or payload.get("next_page_token")
        if not cursor:
            return {"dataPoints": data_points}, connection
        if not isinstance(cursor, str) or cursor in seen:
            raise WearableProviderError("Invalid Google Health pagination.")
        seen.add(cursor)
        params["pageToken"] = cursor


def google_health_data_points(payload):
    data_points = payload.get("dataPoints") or payload.get("data_points") or []
    return data_points if isinstance(data_points, list) else []


def google_health_interval(record):
    return (
        nested_value(record, "interval")
        or nested_value(record, "value", "interval")
        or nested_value(record, "sleep", "interval")
        or nested_value(record, "exercise", "interval")
        or {}
    )


def interval_datetime(interval, *keys):
    for key in keys:
        value = interval.get(key)
        if isinstance(value, str):
            parsed = parse_iso_datetime(value)
            if parsed:
                return parsed

        if isinstance(value, dict):
            date_part = value.get("date") or {}
            time_part = value.get("time") or {}
            if date_part:
                try:
                    return datetime(
                        int(date_part.get("year")),
                        int(date_part.get("month")),
                        int(date_part.get("day")),
                        int(time_part.get("hours") or 0),
                        int(time_part.get("minutes") or 0),
                        int(time_part.get("seconds") or 0),
                        tzinfo=timezone.utc,
                    )
                except (TypeError, ValueError):
                    pass

    return None


def interval_minutes(interval):
    start = interval_datetime(interval, "startTime", "civilStartTime", "start")
    end = interval_datetime(interval, "endTime", "civilEndTime", "end")
    if not start or not end:
        return None

    return round((end - start).total_seconds() / 60, 1)


def google_health_sleep_minutes(payload):
    total = 0
    for data_point in google_health_data_points(payload):
        minutes = interval_minutes(google_health_interval(data_point))
        if minutes:
            total += minutes

    return round(total, 1) if total > 0 else None


def google_health_workout_from_data_point(data_point):
    exercise = data_point.get("exercise") or data_point.get("value") or {}
    interval = google_health_interval(data_point)
    start = interval_datetime(interval, "startTime", "civilStartTime", "start")
    end = interval_datetime(interval, "endTime", "civilEndTime", "end")
    duration = round((end - start).total_seconds() / 60, 1) if start and end else None
    workout_type = (
        exercise.get("exerciseType")
        or exercise.get("activityType")
        or exercise.get("name")
        or "Workout"
    )

    return {
        "provider_workout_id": data_point.get("name") or data_point.get("id"),
        "workout_type": str(workout_type).replace("_", " ").title(),
        "started_at": start.isoformat() if start else None,
        "ended_at": end.isoformat() if end else None,
        "duration_minutes": duration,
        "calories": first_number(exercise.get("calories")),
        "avg_hr": first_number(exercise.get("heartRate")),
        "source_payload": data_point,
    }


def sync_fitbit_data(db, connection):
    end = now_utc().date()
    start = end - timedelta(days=13)
    metrics = {}

    rollups = {
        "steps": ("steps", "steps"),
        "calories_burned": ("total-calories-burned", "calories_burned"),
        "active_minutes": ("active-minutes", "active_minutes"),
        "resting_hr": ("daily-resting-heart-rate", "resting_hr"),
        "hrv": ("daily-heart-rate-variability", "hrv"),
        "weight_kg": ("weight", "weight_kg"),
    }

    for day_offset in range(14):
        date_key = (start + timedelta(days=day_offset)).isoformat()
        values = {"source_payload": {"google_health": {}}}

        for source_name, (data_type, target_field) in rollups.items():
            try:
                payload, connection = google_health_rollup(db, connection, data_type, date_key)
                value = google_health_rollup_value(payload)
                if value is not None:
                    values[target_field] = int(value) if target_field == "steps" else value
                values["source_payload"]["google_health"][source_name] = payload
            except WearableProviderError:
                pass

        try:
            sleep_payload, connection = google_health_list(
                db,
                connection,
                "sleep",
                f'sleep.interval.civil_start_time >= "{date_key}"',
                50,
            )
            sleep_minutes = google_health_sleep_minutes(sleep_payload)
            if sleep_minutes is not None:
                values["sleep_minutes"] = sleep_minutes
            values["source_payload"]["google_health"]["sleep"] = sleep_payload
        except WearableProviderError:
            pass

        metrics[date_key] = values

    workouts = []
    try:
        workouts_payload, connection = google_health_list(
            db,
            connection,
            "exercise",
            f'exercise.interval.civil_start_time >= "{start.isoformat()}"',
            100,
        )
        for data_point in google_health_data_points(workouts_payload):
            workout = google_health_workout_from_data_point(data_point)
            workouts.append(workout)
    except WearableProviderError:
        pass

    return save_sync(db, connection, metrics, workouts)


def sync_oura_data(db, connection):
    # Only the requesting user's current view receives health data. Keep Oura
    # out of stored history, workout matching, readiness scores and AI inputs.
    def fetch(name, params):
        payload, _ = provider_request(db, connection, f"/{name}", params=params)
        return payload

    scopes = connection.scopes.split() if connection.scopes is not None else None
    metrics, workouts, unavailable = oura.collect(fetch, scopes, now_utc())
    current_connection(db, connection)
    latest = max(metrics, default=None)
    sleep_day = max((day for day, values in metrics.items() if "sleep_minutes" in values), default=None)
    workout = max(workouts, key=lambda row: parse_iso_datetime(row["started_at"]), default=None)
    if workout:
        workout.pop("provider_workout_id")

    def view(day):
        if not day:
            return None
        return {"date": day, "recovery_score": None, "resting_hr": None, **metrics[day]}

    return {
        "provider": oura.PROVIDER,
        "daily_metrics_synced": len(metrics),
        "workouts_synced": len(workouts),
        "unavailable": unavailable,
        "status": {
            "connected": True,
            "provider": oura.PROVIDER,
            "last_synced_at": utcnow_iso(),
            "latest_metrics": view(latest),
            "latest_sleep": view(sleep_day),
            "latest_workout": workout,
        },
    }


@dataclass(frozen=True)
class WearableProvider:
    label: str
    api_url: str
    configured: Callable
    authorize: Callable
    exchange: Callable
    refresh: Callable
    sync: Callable
    headers: dict
    revoke: Callable | None = None


PROVIDERS = {
    WHOOP_PROVIDER: WearableProvider(
        "WHOOP", WHOOP_API_BASE_URL, whoop_configured,
        lambda state: (whoop_authorization_url(state), None),
        lambda code, verifier: exchange_whoop_code(code),
        lambda token: request_whoop_token({
            "grant_type": "refresh_token", "refresh_token": token, "scope": "offline",
        }),
        sync_whoop_data, {},
    ),
    FITBIT_PROVIDER: WearableProvider(
        "Fitbit", GOOGLE_HEALTH_API_BASE_URL, fitbit_configured,
        lambda state: (fitbit_authorization_url(state), None),
        lambda code, verifier: exchange_fitbit_code(code),
        lambda token: request_fitbit_token({"grant_type": "refresh_token", "refresh_token": token}),
        sync_fitbit_data, {},
    ),
    oura.PROVIDER: WearableProvider(
        "Oura", oura.API_URL, oura.configured, oura.authorization_url, oura.exchange_code,
        oura.refresh, sync_oura_data, oura.HEADERS, oura.revoke,
    ),
}
