"""Run from backend with python -m unittest discover -s tests."""
import base64
import hashlib
import logging
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch
from urllib.parse import parse_qs, urlsplit

import requests
from cryptography.fernet import Fernet
from fastapi.testclient import TestClient


# main creates tables at import. Set the isolated database before any app imports.
database_dir = tempfile.TemporaryDirectory()
settings = {
    "DATABASE_URL": f"sqlite:///{Path(database_dir.name).as_posix()}/test.sqlite",
    "PYTHON_DOTENV_DISABLED": "1",
    "AUTH_SECRET_KEY": "test-only",
    "TOKEN_ENCRYPTION_KEY": Fernet.generate_key().decode(),
    "FRONTEND_BASE_URL": "http://frontend.test",
}
for prefix in ("OURA", "WHOOP", "GOOGLE_HEALTH"):
    settings[f"{prefix}_CLIENT_ID"] = "test-client"
    settings[f"{prefix}_CLIENT_SECRET"] = "test-secret"
    settings[f"{prefix}_REDIRECT_URI"] = "https://backend.test/callback"

with patch.dict(os.environ, settings):
    from app import database
    if str(database.engine.url) != settings["DATABASE_URL"]:
        raise RuntimeError("Tests require a fresh temporary database.")
    from app import main, models
    from app.services import wearable_service as service
    from app.services import wearable_http


def tearDownModule():
    database.engine.dispose()
    database_dir.cleanup()


def response(body=None, status=200):
    return Mock(status_code=status, json=Mock(return_value=body))


def token(access="access", refresh="refresh", **extra):
    return response({"access_token": access, "refresh_token": refresh, "expires_in": 3600, **extra})


class WearableTests(unittest.TestCase):
    def setUp(self):
        environment = patch.dict(os.environ, settings)
        environment.start()
        self.addCleanup(environment.stop)
        self.client = TestClient(main.app, follow_redirects=False)
        self.addCleanup(self.client.close)
        http = patch("requests.request")
        self.http = http.start()
        self.addCleanup(http.stop)
        self.db = database.SessionLocal()
        self.addCleanup(self.db.close)
        for table in reversed(database.Base.metadata.sorted_tables):
            self.db.execute(table.delete())
        for user in (1, 2):
            self.db.add(models.UserProfile(
                id=user, name="Test", email=f"{user}@example.test", hashed_password="unused",
                age=30, gender="Female", height_cm=165, weight_kg=60, goal="Lose Weight",
                activity_level="Moderate", diet_preference="Veg", experience_level="Beginner",
            ))
        self.db.commit()
        self.headers = self.auth(1)

    def auth(self, user):
        jwt = main.create_access_token({"user_id": user})
        return {"Authorization": f"Bearer {jwt}"}

    def start(self, name="oura"):
        result = self.client.post(f"/integrations/{name}/connect", headers=self.headers)
        self.assertEqual(result.status_code, 200, result.text)
        url = result.json()["authorization_url"]
        self.assertNotIn("test-secret", url)
        self.assertNotIn(self.headers["Authorization"].split()[1], url)
        return parse_qs(urlsplit(url).query)

    def callback(self, state, name="oura", **params):
        return self.client.get(f"/integrations/{name}/callback", params={"state": state, **params})

    def connect(self, name="oura", **extra):
        params = self.start(name)
        self.http.return_value = token(**extra)
        result = self.callback(params["state"][0], name, code="code")
        self.assertIn("status=connected", result.headers["location"])
        return params

    def sync(self, name="oura"):
        return self.client.post(f"/integrations/{name}/sync", headers=self.headers)

    def test_status_and_authentication(self):
        for method, path in [("GET", "status"), ("POST", "oura/connect"),
                             ("POST", "oura/sync"), ("DELETE", "oura")]:
            self.assertEqual(self.client.request(method, f"/integrations/{path}").status_code, 401)
        self.assertEqual(self.client.get("/integrations/oura/connect", params={
            "token": self.headers["Authorization"].split()[1],
        }).status_code, 401)
        self.assertEqual(self.sync("unknown").status_code, 404)
        self.assertEqual(self.sync().status_code, 400)
        os.environ.pop("OURA_CLIENT_SECRET")
        status = self.client.get("/integrations/status", headers=self.headers).json()
        self.assertFalse(status["oura"]["configured"])
        self.assertTrue(status["whoop"]["configured"])
        self.assertTrue(status["fitbit"]["configured"])
        self.assertEqual(self.client.post("/integrations/oura/connect", headers=self.headers).status_code, 503)

    def test_oauth_pkce_and_encrypted_tokens(self):
        params = self.connect()
        self.assertEqual(params["scope"], ["daily heartrate workout"])
        self.assertEqual(params["code_challenge_method"], ["S256"])
        method, url = self.http.call_args.args
        self.assertEqual((method, url), ("POST", "https://api.ouraring.com/oauth/token"))
        body = self.http.call_args.kwargs["data"]
        self.assertEqual(body["redirect_uri"], params["redirect_uri"][0])
        digest = hashlib.sha256(body["code_verifier"].encode()).digest()
        self.assertEqual(params["code_challenge"][0], base64.urlsafe_b64encode(digest).decode().rstrip("="))
        state = self.db.query(models.AuthToken).one()
        self.assertNotEqual(state.token_hash, params["state"][0])
        self.assertEqual(state.token_metadata, "{}")
        stored = self.db.query(models.WearableConnection).one()
        self.assertEqual(service.decrypt_token(stored.access_token_encrypted), "access")
        self.assertEqual(service.decrypt_token(stored.refresh_token_encrypted), "refresh")
        self.assertNotEqual(stored.access_token_encrypted, "access")
        self.assertNotEqual(stored.refresh_token_encrypted, "refresh")
        status = self.client.get("/integrations/status", headers=self.headers).json()
        self.assertTrue(status["oura"]["connected"])
        self.assertNotIn("token", str(status))
        self.assertIn("invalid_state", self.callback(params["state"][0], code="code").headers["location"])
        self.assertEqual(self.http.call_count, 1)

    def test_denial_wrong_provider_expiry_and_failed_exchange(self):
        state = self.start()["state"][0]
        self.assertIn("invalid_state", self.callback(state, "whoop", code="code").headers["location"])
        self.assertIn("provider_denied", self.callback(state, error="access_denied").headers["location"])
        self.assertIn("invalid_state", self.callback(state, code="code").headers["location"])
        expired = self.start()["state"][0]
        self.db.query(models.AuthToken).filter_by(token_hash=main.hash_secure_token(expired)).update({
            "expires_at": "2000-01-01T00:00:00+00:00",
        })
        self.db.commit()
        self.assertIn("invalid_state", self.callback(expired, code="code").headers["location"])
        self.http.assert_not_called()
        self.http.return_value = response({"access_token": "incomplete"})
        failed = self.start()["state"][0]
        self.assertIn("connection_failed", self.callback(failed, code="code").headers["location"])
        self.assertIn("invalid_state", self.callback(failed, code="code").headers["location"])
        self.assertEqual(self.db.query(models.WearableConnection).count(), 0)

    def test_oura_sync_pagination_and_duplicate_prevention(self):
        self.connect()
        day = "2025-02-15"
        workout = {"id": "w1", "activity": "running", "calories": 125,
                   "start_datetime": day + "T07:00:00+02:00", "end_datetime": day + "T07:45:00+02:00"}
        sleep = {"id": "s1", "day": day, "total_sleep_duration": 25200,
                 "average_hrv": 45, "lowest_heart_rate": 49}
        sample = {"timestamp": day + "T04:00:00Z", "bpm": 60}
        data = {
            "daily_sleep": [{"day": day, "score": 90}],
            "daily_readiness": [{"day": day, "score": 24}],
            "sleep": [sleep, sleep, {"id": "s2", "day": day, "total_sleep_duration": 1800},
                      {"id": "s3", "day": day, "type": "deleted", "total_sleep_duration": 3000}],
            "daily_activity": [{"day": day, "steps": 5000, "total_calories": 2100,
                                "low_activity_time": 3600, "medium_activity_time": 1200, "high_activity_time": 300}],
            "heartrate": [sample],
            "workout": [workout, workout],
        }

        def fetch(method, url, params, headers, **kwargs):
            self.assertEqual(headers["Authorization"], "Bearer access")
            self.assertIn("User-Agent", headers)
            name = url.rsplit("/", 1)[1]
            if name == "heartrate":
                self.assertIn("start_datetime", params)
                if params.get("next_token") == "page2":
                    return response({"data": [sample, {"timestamp": day + "T05:00:00Z", "bpm": 80}]})
                return response({"data": data[name], "next_token": "page2"})
            self.assertIn("start_date", params)
            return response({"data": data[name]})

        self.http.side_effect = fetch
        for _ in range(2):
            result = self.sync()
            self.assertEqual(result.status_code, 200, result.text)
            self.assertEqual(result.json()["workouts_synced"], 1)
            self.assertEqual(result.json()["daily_metrics_synced"], 1)
        metric = result.json()["status"]["latest_metrics"]
        self.assertEqual(metric["sleep_minutes"], 450)
        self.assertEqual(metric["sleep_score"], 90)
        self.assertEqual(metric["oura_readiness_score"], 24)
        self.assertIsNone(metric["recovery_score"])
        self.assertIsNone(metric["resting_hr"])
        self.assertEqual(metric["lowest_sleep_hr"], 49)
        self.assertEqual(metric["average_hr"], 70)
        self.assertEqual(metric["hrv"], 45)
        self.assertEqual(metric["active_minutes"], 85)
        self.assertEqual(metric["calories_burned"], 2100)
        self.assertIn("no-store", result.headers["cache-control"])
        workout = result.json()["status"]["latest_workout"]
        self.assertEqual(workout["duration_minutes"], 45)
        self.assertEqual(workout["calories"], 125)
        self.assertNotIn("provider_workout_id", workout)
        self.assertEqual(self.db.query(models.WearableDailyMetric).count(), 0)
        self.assertEqual(self.db.query(models.WearableWorkout).count(), 0)
        self.assertEqual(self.db.query(models.WorkoutSession).count(), 0)
        self.assertEqual(self.db.query(models.ReadinessScore).count(), 0)
        status = self.client.get("/integrations/status", headers=self.headers).json()["oura"]
        self.assertIsNone(status["latest_metrics"])
        self.assertIsNone(status["latest_workout"])
        summary = main.build_wearable_summary(self.db, 1)
        self.assertIsNone(summary["provider"])
        self.assertIsNone(summary["readiness_status"])
        self.assertEqual(summary["history"]["daily_metrics"], [])
        self.assertEqual(summary["history"]["workouts"], [])
        from app.services.ai_coach import build_live_app_context
        profile = self.db.get(models.UserProfile, 1)
        context, _ = build_live_app_context(profile, [], self.db)
        self.assertNotIn("Oura", context)
        self.assertNotIn("7500", context)
        self.assertNotIn("HRV: 45", context)
        exported = self.client.get("/data-export", headers=self.headers).json()
        self.assertEqual(exported["wearable"]["history"]["daily_metrics"], [])
        self.assertEqual(exported["wearable"]["history"]["workouts"], [])
        self.assertEqual(exported["readiness_scores"], [])

    def test_refresh_rotation_and_partial_consent(self):
        self.connect(scope="workout")
        connection = self.db.query(models.WearableConnection).one()
        connection.expires_at = "2000-01-01T00:00:00+00:00"
        self.db.commit()
        self.http.reset_mock()
        self.http.side_effect = [token("rotated", "new-refresh"), response({"data": []})]
        result = self.sync()
        self.assertEqual(result.status_code, 200, result.text)
        self.assertIn("heartrate", result.json()["unavailable"])
        self.assertEqual(self.http.call_count, 2)
        first, second = self.http.call_args_list
        self.assertEqual(first.kwargs["data"]["refresh_token"], "refresh")
        self.assertEqual(second.kwargs["headers"]["Authorization"], "Bearer rotated")
        self.db.refresh(connection)
        self.assertEqual(service.decrypt_token(connection.refresh_token_encrypted), "new-refresh")
        self.assertEqual(connection.scopes, "workout")
        self.http.side_effect = [response(status=401), token("third", "third-refresh"), response(status=401)]
        self.assertEqual(self.sync().status_code, 502)
        self.assertEqual(self.http.call_count, 5)

    def test_multi_provider_readiness_and_disconnect(self):
        self.connect("whoop")
        self.http.return_value = response({"records": []})
        self.assertEqual(self.sync("whoop").status_code, 200)
        self.connect()
        self.http.side_effect = [
            response({"data": [{"day": "2025-02-14", "score": 80}]}),
            response({"data": [{"id": "s1", "day": "2025-02-14", "total_sleep_duration": 27000}]}),
            response({"data": [{"day": "2025-02-14", "score": 28}]}),
            response({"data": [{"day": "2025-02-15", "steps": 500}]}),
            response({"data": []}),
            response({"data": []}),
        ]
        result = self.sync()
        self.assertEqual(result.status_code, 200)
        status = result.json()["status"]
        self.assertEqual(status["latest_sleep"]["sleep_minutes"], 450)
        self.assertEqual(status["latest_metrics"]["steps"], 500)
        self.assertEqual(status["latest_sleep"]["oura_readiness_score"], 28)
        summary = main.build_wearable_summary(self.db, 1)
        self.assertEqual(summary["provider"], "whoop")
        self.http.side_effect = None
        self.http.return_value = response()
        self.client.delete("/integrations/oura", headers=self.headers)
        summary = main.build_wearable_summary(self.db, 1)
        self.assertEqual(summary["provider"], "whoop")
        self.assertIsNone(summary["readiness_status"])
        self.assertEqual(self.db.query(models.WearableDailyMetric).filter_by(provider="oura").count(), 0)

    def test_stale_sync_cannot_write_after_disconnect(self):
        self.connect()
        connection = self.db.query(models.WearableConnection).one()
        self.http.return_value = response()
        self.client.delete("/integrations/oura", headers=self.headers)
        with self.assertRaises(service.WearableProviderError):
            service.current_connection(self.db, connection)
        self.assertEqual(self.db.query(models.WearableDailyMetric).count(), 0)

    def test_unknown_scope_and_403(self):
        self.connect()
        self.http.side_effect = [response(status=403)] * 5 + [response({"data": []})]
        result = self.sync()
        self.assertEqual(result.status_code, 200, result.text)
        self.assertEqual(len(result.json()["unavailable"]), 5)
        self.http.side_effect = [response(status=403)] * 6
        self.assertEqual(self.sync().status_code, 403)

    def test_failed_sync_is_atomic_and_errors_are_sanitized(self):
        self.connect()
        first = response({"data": [{"day": "2025-02-15", "score": 80}]})
        for failure, status in [(response(status=429), 429), (response({"error": "secret"}), 502),
                                (requests.Timeout("secret"), 502)]:
            self.http.side_effect = [first, failure]
            result = self.sync()
            self.assertEqual(result.status_code, status)
            self.assertNotIn("secret", result.text)
            self.assertEqual(self.db.query(models.WearableDailyMetric).count(), 0)
            self.assertIsNone(self.db.query(models.WearableConnection).one().last_synced_at)
        self.http.side_effect = None
        self.http.return_value = response({"data": [], "next_token": "repeat"})
        self.assertEqual(self.sync().status_code, 502)

    def test_disconnect_is_user_scoped_and_revokes(self):
        self.connect()
        pending = self.start()["state"][0]
        self.db.add_all([
            models.WearableDailyMetric(user_id=user, provider="oura", date="2025-01-01", synced_at="2025-01-01")
            for user in (1, 2)
        ])
        self.db.commit()
        self.http.reset_mock()
        self.http.return_value = response()
        self.client.delete("/integrations/oura", headers=self.auth(2))
        self.http.assert_not_called()
        self.assertEqual(self.db.query(models.WearableDailyMetric).one().user_id, 1)
        result = self.client.delete("/integrations/oura", headers=self.headers).json()
        self.assertTrue(result["revoked"])
        self.assertIn("invalid_state", self.callback(pending, code="code").headers["location"])
        self.assertEqual(self.db.query(models.WearableDailyMetric).count(), 0)
        self.assertEqual(self.http.call_args.args[1], "https://api.ouraring.com/oauth/revoke")
        self.assertEqual(self.http.call_args.kwargs["params"]["access_token"], "access")
        self.assertEqual(self.db.query(models.WearableConnection).count(), 0)
        self.connect()
        self.http.return_value = response(status=500)
        result = self.client.delete("/integrations/oura", headers=self.headers).json()
        self.assertFalse(result["revoked"])
        self.assertEqual(self.db.query(models.WearableConnection).count(), 0)

    def test_existing_providers(self):
        for name in ("whoop", "fitbit"):
            self.connect(name)
            self.http.return_value = response({"records": []} if name == "whoop" else {"dataPoints": []})
            result = self.sync(name)
            self.assertEqual(result.status_code, 200, result.text)
            self.assertEqual(result.json()["provider"], name)
            self.assertEqual(result.json()["daily_metrics_synced"], 0 if name == "whoop" else 14)
            self.assertFalse(self.client.delete(f"/integrations/{name}", headers=self.headers).json()["connected"])

    @patch.dict(os.environ, {"SENDGRID_API_KEY": "test-only", "SENDGRID_FROM": "sender@example.test"})
    @patch("app.services.email_service.requests.post")
    def test_email_deletion_needs_confirmation_and_is_user_scoped(self, mail):
        self.connect()
        self.connect("whoop")
        service.upsert_wearable_connection(self.db, 2, "oura", token().json())
        mail.return_value = response(status=202)
        path = "/privacy/oura/request"
        request = self.client.post(path, json={"email": "1@example.test"})
        self.assertEqual(request.status_code, 200)
        unknown = self.client.post(path, json={"email": "missing@example.test"})
        self.assertEqual(request.json(), unknown.json())
        self.client.post(path, json={"email": "1@example.test"})
        mail.assert_called_once()
        payload = mail.call_args.kwargs["json"]
        self.assertEqual(payload["personalizations"][0]["to"][0]["email"], "1@example.test")
        self.assertIn("Oura", payload["subject"])
        body = payload["content"][0]["value"]
        self.assertIn("http://frontend.test/privacy#oura-deletion", body)
        code = body.split("\n\n")[-2]
        self.assertNotIn(code, request.text)
        saved = self.db.query(models.AuthToken).filter_by(purpose=main.OURA_DELETION_PURPOSE).one()
        self.assertEqual(saved.token_hash, main.hash_secure_token(code))
        self.assertEqual(self.db.query(models.WearableConnection).count(), 3)
        self.http.return_value = response()
        confirm = "/privacy/oura/confirm"
        self.assertEqual(self.client.post(confirm, json={"token": "wrong"}).status_code, 400)
        result = self.client.post(confirm, json={"token": code})
        self.assertTrue(result.json()["revoked"])
        self.assertEqual(self.client.post(confirm, json={"token": code}).status_code, 400)
        remaining = self.db.query(models.WearableConnection).all()
        self.assertEqual({(row.user_id, row.provider) for row in remaining}, {(1, "whoop"), (2, "oura")})
        self.assertEqual(self.db.query(models.UserProfile).count(), 2)

    @patch.dict(os.environ, {"SENDGRID_API_KEY": "test-only", "SENDGRID_FROM": "sender@example.test"})
    @patch("app.services.email_service.requests.post")
    def test_deletion_code_expiry_and_failed_delivery(self, mail):
        self.connect()
        request = "/privacy/oura/request"
        confirm = "/privacy/oura/confirm"
        mail.return_value = response(status=500)
        self.client.post(request, json={"email": "1@example.test"})
        code = mail.call_args.kwargs["json"]["content"][0]["value"].split("\n\n")[-2]
        self.assertEqual(self.client.post(confirm, json={"token": code}).status_code, 400)
        mail.return_value = response(status=202)
        self.client.post(request, json={"email": "1@example.test"})
        code = mail.call_args.kwargs["json"]["content"][0]["value"].split("\n\n")[-2]
        self.db.query(models.AuthToken).filter_by(purpose=main.OURA_DELETION_PURPOSE).update({
            "expires_at": "2000-01-01T00:00:00+00:00",
        })
        self.db.commit()
        self.assertEqual(self.client.post(confirm, json={"token": code}).status_code, 400)
        self.assertEqual(self.db.query(models.WearableConnection).count(), 1)
        self.assertEqual(self.client.get(confirm, params={"token": "invalid"}).status_code, 405)

    def test_deletion_without_mail_configuration(self):
        os.environ.pop("SENDGRID_API_KEY", None)
        result = self.client.post("/privacy/oura/request", json={"email": "1@example.test"})
        self.assertEqual(result.status_code, 503)
        self.assertIn("Profile", result.json()["detail"])

    def test_existing_provider_workout_mapping_and_pagination(self):
        start = "2025-02-15T07:00:00Z"
        end = "2025-02-15T07:45:00Z"
        self.connect("whoop")
        workout = {
            "id": "w1", "sport_name": "Running", "start": start, "end": end,
            "score": {"kilojoule": 1000, "strain": 8, "average_heart_rate": 133},
        }
        self.http.side_effect = [
            response({"records": []}),
            response({"records": [{"created_at": start, "score": {"recovery_score": 72}}]}),
            response({"records": []}),
            response({"records": [workout], "next_token": "next"}),
            response({"records": [workout]}),
            response({}),
        ]
        result = self.sync("whoop").json()
        self.assertEqual(result["workouts_synced"], 1)
        self.assertEqual(result["status"]["latest_metrics"]["recovery_score"], 72)
        self.assertEqual(result["status"]["latest_workout"]["calories"], 239)
        self.assertEqual(result["status"]["latest_workout"]["strain"], 8)
        self.assertEqual(self.http.call_args_list[-2].kwargs["params"]["nextToken"], "next")

        self.http.side_effect = None
        self.connect("fitbit")

        def fetch(method, url, params, **kwargs):
            if "/exercise/" in url:
                if params.get("pageToken") == "next":
                    return response({"dataPoints": [{
                        "name": "w1", "exercise": {"exerciseType": "RUNNING", "calories": 300},
                        "interval": {"startTime": start, "endTime": end},
                    }]})
                return response({"dataPoints": [], "nextPageToken": "next"})
            return response({"dataPoints": []})

        self.http.side_effect = fetch
        result = self.sync("fitbit").json()
        self.assertEqual(result["workouts_synced"], 1)
        self.assertEqual(result["status"]["latest_workout"]["duration_minutes"], 45)
        self.assertEqual(result["status"]["latest_workout"]["calories"], 300)
        self.assertEqual(self.db.query(models.WearableWorkout).count(), 2)

    def test_access_log_redaction(self):
        record = logging.LogRecord("uvicorn.access", logging.INFO, "", 0, "%s %s %s %s %s",
                                   ("local", "GET", "/integrations/oura/callback?code=secret", "1.1", 302), None)
        main.RedactIntegrationQueries().filter(record)
        self.assertNotIn("secret", record.getMessage())
        record = logging.LogRecord("urllib3.connectionpool", logging.DEBUG, "", 0, "%s %s",
                                   ("GET", "/oauth/revoke?access_token=secret"), None)
        wearable_http.RedactRevocationURL().filter(record)
        self.assertNotIn("secret", record.getMessage())
