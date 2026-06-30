import json
import os
import secrets
import string
from datetime import datetime, timedelta, timezone
from urllib.parse import urlencode

import requests
from cryptography.fernet import Fernet, InvalidToken

from app import models
from app.services.auth_service import utcnow_iso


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


class WearableConfigError(RuntimeError):
    pass


class WearableProviderError(RuntimeError):
    pass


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


def whoop_env(name):
    value = os.getenv(name)
    if not value:
        raise WearableConfigError(f"{name} is not configured")

    return value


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


def google_health_env(name):
    value = os.getenv(name)
    if not value:
        raise WearableConfigError(f"{name} is not configured")

    return value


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


def generate_whoop_state():
    alphabet = string.ascii_letters + string.digits
    return "".join(secrets.choice(alphabet) for _ in range(8))


def generate_oauth_state():
    return generate_whoop_state()


def whoop_authorization_url(state):
    params = {
        "client_id": whoop_env("WHOOP_CLIENT_ID"),
        "redirect_uri": whoop_env("WHOOP_REDIRECT_URI"),
        "response_type": "code",
        "scope": " ".join(WHOOP_SCOPES),
        "state": state,
    }
    return f"{WHOOP_AUTH_URL}?{urlencode(params)}"


def fitbit_authorization_url(state):
    params = {
        "client_id": google_health_env("GOOGLE_HEALTH_CLIENT_ID"),
        "redirect_uri": google_health_env("GOOGLE_HEALTH_REDIRECT_URI"),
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
        "client_id": whoop_env("WHOOP_CLIENT_ID"),
        "client_secret": whoop_env("WHOOP_CLIENT_SECRET"),
    }

    if payload.get("grant_type") == "authorization_code":
        data["redirect_uri"] = whoop_env("WHOOP_REDIRECT_URI")

    response = requests.post(
        WHOOP_TOKEN_URL,
        data={key: value for key, value in data.items() if value},
        timeout=20,
    )

    if not response.ok:
        raise WearableProviderError("WHOOP token request failed")

    return response.json()


def exchange_whoop_code(code):
    return request_whoop_token({
        "grant_type": "authorization_code",
        "code": code,
    })


def request_fitbit_token(payload):
    data = {
        **payload,
        "client_id": google_health_env("GOOGLE_HEALTH_CLIENT_ID"),
        "client_secret": google_health_env("GOOGLE_HEALTH_CLIENT_SECRET"),
    }

    response = requests.post(
        GOOGLE_HEALTH_TOKEN_URL,
        data={key: value for key, value in data.items() if value},
        headers={"Content-Type": "application/x-www-form-urlencoded"},
        timeout=20,
    )

    if not response.ok:
        raise WearableProviderError("Google Health token request failed")

    return response.json()


def exchange_fitbit_code(code):
    return request_fitbit_token({
        "grant_type": "authorization_code",
        "code": code,
        "redirect_uri": google_health_env("GOOGLE_HEALTH_REDIRECT_URI"),
    })


def token_expiry_iso(token_payload):
    expires_in = int(token_payload.get("expires_in") or 3600)
    return (now_utc() + timedelta(seconds=expires_in)).isoformat()


def upsert_wearable_connection(db, user_id, provider, token_payload):
    connection = db.query(models.WearableConnection).filter(
        models.WearableConnection.user_id == user_id,
        models.WearableConnection.provider == provider,
    ).first()

    if not connection:
        connection = models.WearableConnection(
            user_id=user_id,
            provider=provider,
            connected_at=utcnow_iso(),
            access_token_encrypted="",
        )
        db.add(connection)

    refresh_token = token_payload.get("refresh_token")
    existing_refresh = connection.refresh_token_encrypted

    connection.access_token_encrypted = encrypt_token(token_payload.get("access_token"))
    connection.refresh_token_encrypted = (
        encrypt_token(refresh_token)
        if refresh_token
        else existing_refresh
    )
    connection.expires_at = token_expiry_iso(token_payload)
    connection.scopes = token_payload.get("scope") or " ".join(WHOOP_SCOPES)
    db.commit()
    db.refresh(connection)
    return connection


def refresh_whoop_connection(db, connection):
    refresh_token = decrypt_token(connection.refresh_token_encrypted)
    if not refresh_token:
        raise WearableProviderError("WHOOP refresh token is missing")

    token_payload = request_whoop_token({
        "grant_type": "refresh_token",
        "refresh_token": refresh_token,
        "scope": "offline",
    })
    return upsert_wearable_connection(
        db,
        connection.user_id,
        WHOOP_PROVIDER,
        token_payload,
    )


def refresh_fitbit_connection(db, connection):
    refresh_token = decrypt_token(connection.refresh_token_encrypted)
    if not refresh_token:
        raise WearableProviderError("Fitbit refresh token is missing")

    token_payload = request_fitbit_token({
        "grant_type": "refresh_token",
        "refresh_token": refresh_token,
    })
    return upsert_wearable_connection(
        db,
        connection.user_id,
        FITBIT_PROVIDER,
        token_payload,
    )


def access_token_for_connection(db, connection):
    expires_at = parse_iso_datetime(connection.expires_at)

    if expires_at and expires_at <= now_utc() + timedelta(seconds=60):
        if connection.provider == FITBIT_PROVIDER:
            connection = refresh_fitbit_connection(db, connection)
        else:
            connection = refresh_whoop_connection(db, connection)

    return decrypt_token(connection.access_token_encrypted), connection


def whoop_get(db, connection, path, params=None):
    access_token, connection = access_token_for_connection(db, connection)

    response = requests.get(
        f"{WHOOP_API_BASE_URL}{path}",
        headers={"Authorization": f"Bearer {access_token}"},
        params=params or {},
        timeout=25,
    )

    if response.status_code == 401:
        connection = refresh_whoop_connection(db, connection)
        access_token = decrypt_token(connection.access_token_encrypted)
        response = requests.get(
            f"{WHOOP_API_BASE_URL}{path}",
            headers={"Authorization": f"Bearer {access_token}"},
            params=params or {},
            timeout=25,
        )

    if not response.ok:
        raise WearableProviderError(f"WHOOP request failed for {path}")

    return response.json(), connection


def whoop_collection(db, connection, path, params=None):
    records = []
    next_token = None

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


def fitbit_get(db, connection, path, params=None):
    access_token, connection = access_token_for_connection(db, connection)

    response = requests.get(
        f"{GOOGLE_HEALTH_API_BASE_URL}{path}",
        headers={"Authorization": f"Bearer {access_token}"},
        params=params or {},
        timeout=25,
    )

    if response.status_code == 401:
        connection = refresh_fitbit_connection(db, connection)
        access_token = decrypt_token(connection.access_token_encrypted)
        response = requests.get(
            f"{GOOGLE_HEALTH_API_BASE_URL}{path}",
            headers={"Authorization": f"Bearer {access_token}"},
            params=params or {},
            timeout=25,
        )

    if not response.ok:
        raise WearableProviderError(f"Google Health request failed for {path}")

    return response.json(), connection


def fitbit_post(db, connection, path, payload=None):
    access_token, connection = access_token_for_connection(db, connection)

    response = requests.post(
        f"{GOOGLE_HEALTH_API_BASE_URL}{path}",
        headers={
            "Authorization": f"Bearer {access_token}",
            "Content-Type": "application/json",
        },
        json=payload or {},
        timeout=25,
    )

    if response.status_code == 401:
        connection = refresh_fitbit_connection(db, connection)
        access_token = decrypt_token(connection.access_token_encrypted)
        response = requests.post(
            f"{GOOGLE_HEALTH_API_BASE_URL}{path}",
            headers={
                "Authorization": f"Bearer {access_token}",
                "Content-Type": "application/json",
            },
            json=payload or {},
            timeout=25,
        )

    if not response.ok:
        raise WearableProviderError(f"Google Health request failed for {path}")

    return response.json(), connection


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


def upsert_workout(db, user_id, provider, workout):
    provider_workout_id = str(workout.get("id") or workout.get("workout_id") or "")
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
            synced_at=utcnow_iso(),
        )
        db.add(stored)

    score = workout.get("score") or {}
    stored.workout_type = str(workout.get("sport_name") or workout.get("sport_id") or "Workout")
    stored.started_at = iso_or_none(workout.get("start"))
    stored.ended_at = iso_or_none(workout.get("end"))
    stored.duration_minutes = duration_minutes(workout.get("start"), workout.get("end"))
    stored.calories = kilojoule_to_calories(score.get("kilojoule"))
    stored.avg_hr = safe_number(score.get("average_heart_rate"))
    stored.max_hr = safe_number(score.get("max_heart_rate"))
    stored.strain = safe_number(score.get("strain"))
    stored.source_payload = json.dumps(workout)
    stored.synced_at = utcnow_iso()
    return stored


def upsert_fitbit_workout(db, user_id, workout):
    provider_workout_id = str(
        workout.get("name")
        or workout.get("id")
        or workout.get("provider_workout_id")
        or ""
    )
    if not provider_workout_id:
        return None

    stored = db.query(models.WearableWorkout).filter(
        models.WearableWorkout.user_id == user_id,
        models.WearableWorkout.provider == FITBIT_PROVIDER,
        models.WearableWorkout.provider_workout_id == provider_workout_id,
    ).first()

    if not stored:
        stored = models.WearableWorkout(
            user_id=user_id,
            provider=FITBIT_PROVIDER,
            provider_workout_id=provider_workout_id,
            synced_at=utcnow_iso(),
        )
        db.add(stored)

    stored.workout_type = str(workout.get("workout_type") or "Workout")
    stored.started_at = iso_or_none(workout.get("started_at"))
    stored.ended_at = iso_or_none(workout.get("ended_at"))
    stored.duration_minutes = safe_number(workout.get("duration_minutes"))
    stored.calories = safe_number(workout.get("calories"))
    stored.avg_hr = safe_number(workout.get("avg_hr"))
    stored.max_hr = None
    stored.strain = None
    stored.source_payload = json.dumps(workout)
    stored.synced_at = utcnow_iso()
    return stored


def latest_wearable_summary(db, user_id, provider=WHOOP_PROVIDER):
    connection = db.query(models.WearableConnection).filter(
        models.WearableConnection.user_id == user_id,
        models.WearableConnection.provider == provider,
    ).first()
    latest_metric = db.query(models.WearableDailyMetric).filter(
        models.WearableDailyMetric.user_id == user_id,
        models.WearableDailyMetric.provider == provider,
    ).order_by(models.WearableDailyMetric.date.desc()).first()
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

    daily_written = 0
    for date_key, values in metrics_by_date.items():
        upsert_daily_metric(db, connection.user_id, WHOOP_PROVIDER, date_key, values)
        daily_written += 1

    workout_written = 0
    for workout in workouts:
        if upsert_workout(db, connection.user_id, WHOOP_PROVIDER, workout):
            workout_written += 1

    connection.last_synced_at = utcnow_iso()
    db.commit()

    return {
        "provider": WHOOP_PROVIDER,
        "daily_metrics_synced": daily_written,
        "workouts_synced": workout_written,
        "last_synced_at": connection.last_synced_at,
    }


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
    return fitbit_get(
        db,
        connection,
        f"/users/me/dataTypes/{data_type}/dataPoints",
        {
            "filter": filter_value,
            "pageSize": page_size,
        },
    )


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
    daily_written = 0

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

        upsert_daily_metric(db, connection.user_id, FITBIT_PROVIDER, date_key, values)
        daily_written += 1

    workout_written = 0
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
            if upsert_fitbit_workout(db, connection.user_id, workout):
                workout_written += 1
    except WearableProviderError:
        pass

    connection.last_synced_at = utcnow_iso()
    db.commit()

    return {
        "provider": FITBIT_PROVIDER,
        "daily_metrics_synced": daily_written,
        "workouts_synced": workout_written,
        "last_synced_at": connection.last_synced_at,
    }
