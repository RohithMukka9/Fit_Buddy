from datetime import date, timedelta

from app.services.profile_normalization import goal_key


def _parse_energy_level(value):
    try:
        return float(value)
    except (TypeError, ValueError):
        normalized = str(value).strip().lower()
        mapping = {
            "low": 3.0,
            "medium": 5.0,
            "high": 7.0,
            "very high": 8.0,
            "very low": 2.0,
        }
        return mapping.get(normalized, None)


def _safe_divide(numerator, denominator):
    return numerator / denominator if denominator else 0


def _format_date(target_date):
    return target_date.isoformat()


def _estimate_goal_date(goal, start_weight, latest_weight, weeks, weekly_change):
    if weeks < 1 or weekly_change == 0:
        return None

    normalized_goal = goal_key(goal)

    if normalized_goal == "lose_weight" and weekly_change < 0:
        target_change = abs(start_weight) * 0.035
        weeks_to_goal = target_change / abs(weekly_change)
    elif normalized_goal == "gain_muscle" and weekly_change > 0:
        target_change = abs(start_weight) * 0.02
        weeks_to_goal = target_change / weekly_change
    elif normalized_goal in {"strength", "endurance"}:
        if abs(weekly_change) <= abs(start_weight) * 0.002:
            return _format_date(date.today() + timedelta(days=28))
        return None
    else:
        return None

    if weeks_to_goal <= 0 or weeks_to_goal > 52:
        return None

    target_date = date.today() + timedelta(days=round(weeks_to_goal * 7))
    return _format_date(target_date)


def _compute_goal_progress(goal, start_weight, latest_weight, workout_consistency, diet_consistency):
    weight_change = latest_weight - start_weight
    normalized_goal = goal_key(goal)

    if normalized_goal == "lose_weight":
        if weight_change < 0:
            percent = abs(weight_change) / max(abs(start_weight), 1) * 100 * 0.6
            percent += workout_consistency * 0.2 + diet_consistency * 0.2
        else:
            percent = workout_consistency * 0.3 + diet_consistency * 0.3
    elif normalized_goal == "gain_muscle":
        if weight_change > 0:
            percent = weight_change / max(abs(start_weight), 1) * 100 * 0.8
            percent += workout_consistency * 0.1 + diet_consistency * 0.1
        else:
            percent = workout_consistency * 0.5 + diet_consistency * 0.3
    elif normalized_goal in {"strength", "endurance"}:
        weight_stability = max(0, 100 - abs(weight_change) / max(abs(start_weight), 1) * 100)
        percent = weight_stability * 0.6 + workout_consistency * 0.2 + diet_consistency * 0.2
    else:
        percent = (workout_consistency + diet_consistency) / 2

    return min(max(round(percent), 0), 100)


def _parse_checkin_date(value):
    if not value:
        return None

    try:
        return date.fromisoformat(str(value)[:10])
    except (TypeError, ValueError):
        return None


def _compute_current_streak(checkins):
    dated_scores = {}

    for checkin in checkins:
        checkin_day = _parse_checkin_date(getattr(checkin, "checkin_date", None))

        if checkin_day is None:
            continue

        qualifies = (
            checkin.workout_adherence >= 70 and
            checkin.diet_adherence >= 70
        )
        dated_scores[checkin_day] = dated_scores.get(checkin_day, False) or qualifies

    if not dated_scores:
        legacy_streak = 0
        for checkin in checkins:
            if checkin.workout_adherence >= 70:
                legacy_streak += 1
            else:
                break
        return legacy_streak

    today = date.today()
    yesterday = today - timedelta(days=1)

    if today in dated_scores:
        cursor = today
    elif yesterday in dated_scores:
        cursor = yesterday
    else:
        cursor = max(dated_scores)

    current_streak = 0
    while dated_scores.get(cursor):
        current_streak += 1
        cursor = cursor - timedelta(days=1)

    return current_streak


def generate_progress_analytics(profile, checkins):
    if not checkins:
        return {
            "weight_change_kg": 0,
            "workout_consistency": 0,
            "diet_consistency": 0,
            "average_sleep": 0,
            "average_energy": 0,
            "current_streak": 0,
            "best_week": 0,
            "goal_progress_percent": 0,
            "projected_goal_date": None,
        }

    latest = checkins[0]
    start_weight = profile.weight_kg
    current_weight = latest.current_weight

    workout_consistency = round(
        sum(item.workout_adherence for item in checkins)
        / len(checkins)
    )
    diet_consistency = round(
        sum(item.diet_adherence for item in checkins)
        / len(checkins)
    )
    average_sleep = round(
        sum(item.sleep_hours for item in checkins)
        / len(checkins),
        1
    )

    energy_values = [
        value for value in (
            _parse_energy_level(item.energy_level) for item in checkins
        )
        if value is not None
    ]
    average_energy = round(sum(energy_values) / len(energy_values), 1) if energy_values else 0

    current_streak = _compute_current_streak(checkins)

    best_week = max(item.workout_adherence for item in checkins)

    # Project trend using sequential check-ins.
    sorted_checkins = sorted(checkins, key=lambda item: item.id)
    intervals = len(sorted_checkins) - 1
    if intervals >= 1:
        weight_delta = sorted_checkins[-1].current_weight - start_weight
        weekly_change = weight_delta / intervals
    else:
        weekly_change = 0

    goal_progress_percent = _compute_goal_progress(
        profile.goal,
        start_weight,
        current_weight,
        workout_consistency,
        diet_consistency,
    )

    projected_goal_date = _estimate_goal_date(
        profile.goal,
        start_weight,
        current_weight,
        intervals,
        weekly_change,
    )

    return {
        "weight_change_kg": round(current_weight - start_weight, 1),
        "workout_consistency": workout_consistency,
        "diet_consistency": diet_consistency,
        "average_sleep": average_sleep,
        "average_energy": average_energy,
        "current_streak": current_streak,
        "best_week": best_week,
        "goal_progress_percent": goal_progress_percent,
        "projected_goal_date": projected_goal_date,
    }
