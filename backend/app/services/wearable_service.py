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
FITBIT_AUTH_URL = "https://www.fitbit.com/oauth2/authorize"
FITBIT_TOKEN_URL = "https://api.fitbit.com/oauth2/token"
FITBIT_API_BASE_URL = "https://api.fitbit.com"
FITBIT_SCOPES = [
    "activity",
    "heartrate",
    "profile",
    "sleep",
    "weight",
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


def fitbit_env(name):
    value = os.getenv(name)
    if not value:
        raise WearableConfigError(f"{name} is not configured")

    return value


def fitbit_configured():
    return all(
        os.getenv(name)
        for name in [
            "FITBIT_CLIENT_ID",
            "FITBIT_CLIENT_SECRET",
            "FITBIT_REDIRECT_URI",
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
        "client_id": fitbit_env("FITBIT_CLIENT_ID"),
        "redirect_uri": fitbit_env("FITBIT_REDIRECT_URI"),
        "response_type": "code",
        "scope": " ".join(FITBIT_SCOPES),
        "state": state,
    }
    return f"{FITBIT_AUTH_URL}?{urlencode(params)}"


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
    response = requests.post(
        FITBIT_TOKEN_URL,
        data={key: value for key, value in payload.items() if value},
        auth=(fitbit_env("FITBIT_CLIENT_ID"), fitbit_env("FITBIT_CLIENT_SECRET")),
        headers={"Content-Type": "application/x-www-form-urlencoded"},
        timeout=20,
    )

    if not response.ok:
        raise WearableProviderError("Fitbit token request failed")

    return response.json()


def exchange_fitbit_code(code):
    return request_fitbit_token({
        "grant_type": "authorization_code",
        "code": code,
        "redirect_uri": fitbit_env("FITBIT_REDIRECT_URI"),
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
        f"{FITBIT_API_BASE_URL}{path}",
        headers={"Authorization": f"Bearer {access_token}"},
        params=params or {},
        timeout=25,
    )

    if response.status_code == 401:
        connection = refresh_fitbit_connection(db, connection)
        access_token = decrypt_token(connection.access_token_encrypted)
        response = requests.get(
            f"{FITBIT_API_BASE_URL}{path}",
            headers={"Authorization": f"Bearer {access_token}"},
            params=params or {},
            timeout=25,
        )

    if not response.ok:
        raise WearableProviderError(f"Fitbit request failed for {path}")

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
    provider_workout_id = str(workout.get("logId") or workout.get("activityLogId") or "")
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

    start_time = workout.get("startTime")
    date_key = workout.get("startDate")
    started_at = f"{date_key}T{start_time}" if date_key and start_time else date_key
    duration_ms = safe_number(workout.get("duration"))

    stored.workout_type = str(workout.get("activityName") or "Workout")
    stored.started_at = iso_or_none(started_at)
    stored.ended_at = None
    stored.duration_minutes = round(duration_ms / 60000, 1) if duration_ms else None
    stored.calories = safe_number(workout.get("calories"))
    stored.avg_hr = safe_number(workout.get("averageHeartRate"))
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


def fitbit_sleep_score(sleep_payload):
    summary = sleep_payload.get("summary") or {}
    efficiency = safe_number(summary.get("efficiency"))
    if efficiency is not None:
        return efficiency

    sleep_records = sleep_payload.get("sleep") or []
    scores = [
        safe_number(record.get("efficiency"))
        for record in sleep_records
        if safe_number(record.get("efficiency")) is not None
    ]
    if not scores:
        return None

    return round(sum(scores) / len(scores), 1)


def fitbit_resting_hr(heart_payload):
    datasets = heart_payload.get("activities-heart") or []
    for item in datasets:
        value = item.get("value") or {}
        resting = safe_number(value.get("restingHeartRate"))
        if resting is not None:
            return resting

    return None


def sync_fitbit_data(db, connection):
    end = now_utc().date()
    start = end - timedelta(days=13)
    daily_written = 0

    for day_offset in range(14):
        date_key = (start + timedelta(days=day_offset)).isoformat()
        values = {"source_payload": {}}

        activities, connection = fitbit_get(
            db,
            connection,
            f"/1/user/-/activities/date/{date_key}.json",
        )
        summary = activities.get("summary") or {}
        values.update({
            "steps": int(safe_number(summary.get("steps")) or 0),
            "calories_burned": safe_number(summary.get("caloriesOut")),
            "active_minutes": safe_number(summary.get("fairlyActiveMinutes") or 0)
            + safe_number(summary.get("veryActiveMinutes") or 0),
        })
        values["source_payload"]["activities"] = activities

        try:
            sleep, connection = fitbit_get(
                db,
                connection,
                f"/1.2/user/-/sleep/date/{date_key}.json",
            )
            sleep_summary = sleep.get("summary") or {}
            values["sleep_minutes"] = safe_number(sleep_summary.get("totalMinutesAsleep"))
            values["sleep_score"] = fitbit_sleep_score(sleep)
            values["source_payload"]["sleep"] = sleep
        except WearableProviderError:
            pass

        try:
            heart, connection = fitbit_get(
                db,
                connection,
                f"/1/user/-/activities/heart/date/{date_key}/1d.json",
            )
            values["resting_hr"] = fitbit_resting_hr(heart)
            values["source_payload"]["heart"] = heart
        except WearableProviderError:
            pass

        try:
            weight, connection = fitbit_get(
                db,
                connection,
                f"/1/user/-/body/log/weight/date/{date_key}.json",
            )
            weight_logs = weight.get("weight") or []
            if weight_logs:
                values["weight_kg"] = safe_number(weight_logs[-1].get("weight"))
                values["source_payload"]["weight"] = weight
        except WearableProviderError:
            pass

        upsert_daily_metric(db, connection.user_id, FITBIT_PROVIDER, date_key, values)
        daily_written += 1

    workouts_payload, connection = fitbit_get(
        db,
        connection,
        "/1/user/-/activities/list.json",
        {
            "afterDate": start.isoformat(),
            "sort": "desc",
            "offset": 0,
            "limit": 20,
        },
    )
    workouts = workouts_payload.get("activities") or []
    workout_written = 0
    for workout in workouts:
        if upsert_fitbit_workout(db, connection.user_id, workout):
            workout_written += 1

    connection.last_synced_at = utcnow_iso()
    db.commit()

    return {
        "provider": FITBIT_PROVIDER,
        "daily_metrics_synced": daily_written,
        "workouts_synced": workout_written,
        "last_synced_at": connection.last_synced_at,
    }
