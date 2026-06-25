from app.services.profile_normalization import goal_key, normalize_level


def calculate_bmi(weight_kg, height_cm):
    height_m = height_cm / 100
    bmi = weight_kg / (height_m ** 2)
    return round(bmi, 2)


def calculate_bmr(weight_kg, height_cm, age, gender):
    if gender.lower() == "male":
        bmr = (
            10 * weight_kg
            + 6.25 * height_cm
            - 5 * age
            + 5
        )
    else:
        bmr = (
            10 * weight_kg
            + 6.25 * height_cm
            - 5 * age
            - 161
        )

    return round(bmr, 2)

def calculate_tdee(bmr, activity_level):

    activity_multipliers = {
        "sedentary": 1.2,
        "light": 1.375,
        "moderate": 1.55,
        "active": 1.725,
        "very_active": 1.9,
        "Beginner": 1.375,
        "Intermediate": 1.55,
        "Advanced": 1.725,
    }

    multiplier = activity_multipliers.get(
        activity_level,
        activity_multipliers.get(normalize_level(activity_level), 1.375)
    )

    tdee = bmr * multiplier

    return round(tdee, 2)

def calculate_goal_calories(tdee, goal):
    normalized_goal = goal_key(goal)

    if normalized_goal == "lose_weight":
        return round(tdee - 500, 2)

    if normalized_goal == "gain_muscle":
        return round(tdee + 300, 2)

    if normalized_goal in {"strength", "endurance"}:
        return round(tdee + 150, 2)

    return round(tdee, 2)
