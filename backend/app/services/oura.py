"""Oura V2 OAuth and normalization of user collection records."""
import base64
import hashlib
import os
import secrets
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from urllib.parse import urlencode

from app.services.wearable_http import (
    WearablePermissionError,
    WearableProviderError,
    request,
    request_token,
    required_env,
)

PROVIDER = "oura"
SCOPES = ("daily", "heartrate", "workout")
API_URL = "https://api.ouraring.com/v2/usercollection"
HEADERS = {"User-Agent": "FitBuddy/1.0"}
COLLECTIONS = {
    "daily": ("daily_sleep", "sleep", "daily_readiness", "daily_activity"),
    "heartrate": ("heartrate",),
    "workout": ("workout",),
}


def configured():
    return all(os.getenv(name) for name in (
        "OURA_CLIENT_ID", "OURA_CLIENT_SECRET", "OURA_REDIRECT_URI", "TOKEN_ENCRYPTION_KEY"
    ))


def authorization_url(state):
    verifier = secrets.token_urlsafe(48)
    digest = hashlib.sha256(verifier.encode("ascii")).digest()
    params = {
        "client_id": required_env("OURA_CLIENT_ID"),
        "redirect_uri": required_env("OURA_REDIRECT_URI"),
        "response_type": "code",
        "scope": " ".join(SCOPES),
        "state": state,
        "code_challenge": base64.urlsafe_b64encode(digest).decode("ascii").rstrip("="),
        "code_challenge_method": "S256",
    }
    return f"https://cloud.ouraring.com/oauth/authorize?{urlencode(params)}", verifier


def token_request(grant):
    payload = request_token("https://api.ouraring.com/oauth/token", {
        **grant,
        "client_id": required_env("OURA_CLIENT_ID"),
        "client_secret": required_env("OURA_CLIENT_SECRET"),
    }, "Oura", HEADERS)
    if not isinstance(payload.get("refresh_token"), str) or not payload["refresh_token"]:
        raise WearableProviderError("Oura did not return a refresh token. Please reconnect.")
    return payload


def exchange_code(code, verifier):
    if not verifier:
        raise WearableProviderError("Missing Oura authorization verifier.")
    return token_request({
        "grant_type": "authorization_code",
        "code": code,
        "redirect_uri": required_env("OURA_REDIRECT_URI"),
        "code_verifier": verifier,
    })


def refresh(refresh_token):
    return token_request({"grant_type": "refresh_token", "refresh_token": refresh_token})


def revoke(access_token):
    response = request("GET", "https://api.ouraring.com/oauth/revoke",
                       params={"access_token": access_token}, headers=HEADERS)
    if not 200 <= response.status_code < 300:
        raise WearableProviderError("Oura revocation failed. Revoke access in Oura.")


def collection(fetch, name, params):
    records = []
    seen = set()
    while True:
        payload = fetch(name, params)
        if not isinstance(payload, dict) or not isinstance(payload.get("data"), list):
            raise WearableProviderError("Invalid Oura collection response.")
        records.extend(payload["data"])
        cursor = payload.get("next_token")
        if not cursor:
            return records
        if not isinstance(cursor, str) or cursor in seen or len(seen) >= 100:
            raise WearableProviderError("Invalid Oura pagination. Try again later.")
        seen.add(cursor)
        params = {**params, "next_token": cursor}


def collect(fetch, scopes, end):
    start = end.date() - timedelta(days=13)
    dates = {"start_date": start.isoformat(), "end_date": (end.date() + timedelta(days=1)).isoformat()}
    times = {
        "start_datetime": datetime.combine(start, datetime.min.time(), timezone.utc).isoformat(),
        "end_datetime": end.isoformat(),
    }
    records = {}
    unavailable = []
    for scope, names in COLLECTIONS.items():
        if scopes is not None and scope not in scopes:
            unavailable.extend(names)
            continue
        for name in names:
            try:
                records[name] = collection(fetch, name, times if name == "heartrate" else dates)
            except WearablePermissionError:
                # A user can decline individual scopes. A 403 can also indicate a lapsed membership.
                unavailable.append(name)
    if not records:
        raise WearablePermissionError("Oura access unavailable. Check permissions and membership.")
    try:
        metrics = daily_metrics(records)
        workouts = normalize_workouts(records.get("workout", []))
    except (TypeError, KeyError, ValueError, OverflowError, AttributeError):
        raise WearableProviderError("Invalid Oura data. Try again later.") from None
    return metrics, workouts, unavailable


def daily_metrics(records):
    metrics = defaultdict(dict)
    for name, field in (("daily_sleep", "sleep_score"), ("daily_readiness", "oura_readiness_score")):
        for row in records.get(name, []):
            if row.get("score") is not None:
                metrics[date.fromisoformat(row["day"]).isoformat()][field] = row["score"]

    for row in records.get("daily_activity", []):
        day = date.fromisoformat(row["day"]).isoformat()
        values = metrics[day]
        values["steps"] = row.get("steps")
        values["calories_burned"] = row.get("total_calories")
        seconds = [row.get(f"{level}_activity_time") for level in ("low", "medium", "high")]
        if all(value is not None for value in seconds):
            values["active_minutes"] = round(sum(seconds) / 60, 1)

    periods = defaultdict(list)
    for row in {row["id"]: row for row in records.get("sleep", [])}.values():
        if row.get("type") not in ("deleted", "rest") and row.get("total_sleep_duration"):
            periods[date.fromisoformat(row["day"]).isoformat()].append(row)
    for day, sleeps in periods.items():
        values = metrics[day]
        values["sleep_minutes"] = round(sum(row["total_sleep_duration"] for row in sleeps) / 60, 1)
        hrv = [row for row in sleeps if row.get("average_hrv") is not None]
        if hrv:
            weighted = sum(row["average_hrv"] * row["total_sleep_duration"] for row in hrv)
            values["hrv"] = round(weighted / sum(row["total_sleep_duration"] for row in hrv), 1)
        lows = [row["lowest_heart_rate"] for row in sleeps if row.get("lowest_heart_rate") is not None]
        if lows:
            values["lowest_sleep_hr"] = min(lows)

    # Oura samples are UTC. Keep the daily average separate from resting and sleeping HR.
    heart_rates = defaultdict(list)
    seen = set()
    for row in records.get("heartrate", []):
        stamp = datetime.fromisoformat(row["timestamp"].replace("Z", "+00:00"))
        if stamp.tzinfo is None:
            raise ValueError("Heart rate timestamp requires a timezone.")
        stamp = stamp.astimezone(timezone.utc)
        if stamp not in seen:
            heart_rates[stamp.date().isoformat()].append(row["bpm"])
            seen.add(stamp)
    for day, rates in heart_rates.items():
        metrics[day]["average_hr"] = round(sum(rates) / len(rates), 1)

    return {day: values for day, values in metrics.items() if any(v is not None for v in values.values())}


def normalize_workouts(rows):
    workouts = {}
    for row in rows:
        start = datetime.fromisoformat(row["start_datetime"].replace("Z", "+00:00"))
        end = datetime.fromisoformat(row["end_datetime"].replace("Z", "+00:00"))
        if not row["id"] or end < start or not start.tzinfo or not end.tzinfo:
            raise ValueError("Invalid workout.")
        workouts[row["id"]] = {
            "provider_workout_id": row["id"],
            "workout_type": row.get("activity") or "Workout",
            "started_at": start.isoformat(),
            "ended_at": end.isoformat(),
            "duration_minutes": round((end - start).total_seconds() / 60, 1),
            "calories": row.get("calories"),
        }
    return list(workouts.values())
