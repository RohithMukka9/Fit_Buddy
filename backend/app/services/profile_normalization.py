def _clean(value):
    return str(value or "").strip()


def _key(value):
    return _clean(value).lower().replace("_", " ").replace("-", " ")


def normalize_goal(value):
    goal = _key(value)

    aliases = {
        "lose weight": "Lose Weight",
        "weight loss": "Lose Weight",
        "fat loss": "Lose Weight",
        "lose": "Lose Weight",
        "muscle gain": "BodyBuilding",
        "gain muscle": "BodyBuilding",
        "bodybuilding": "BodyBuilding",
        "body building": "BodyBuilding",
        "muscle gain / bodybuilding": "BodyBuilding",
        "muscle gain / body building": "BodyBuilding",
        "strength": "Strength",
        "strength training": "Strength",
        "maintain": "Strength",
        "maintain fitness": "Strength",
        "general fitness": "Strength",
        "endurance": "Endurance",
        "endurance training": "Endurance",
    }

    return aliases.get(goal, _clean(value) or "Lose Weight")


def normalize_level(value):
    level = _key(value)

    aliases = {
        "beginner": "Beginner",
        "sedentary": "Beginner",
        "light": "Beginner",
        "intermediate": "Intermediate",
        "moderate": "Intermediate",
        "active": "Intermediate",
        "advanced": "Advanced",
        "very active": "Advanced",
        "expert": "Advanced",
    }

    return aliases.get(level, "Beginner")


def normalize_diet_preference(value):
    diet = _key(value)

    if diet in {"non veg", "nonveg", "non vegetarian", "omnivore", "string"}:
        return "non_veg"
    if diet in {"veg", "vegetarian"}:
        return "veg"
    if diet == "vegan":
        return "vegan"

    return _clean(value) or "non_veg"


def goal_key(value):
    normalized = normalize_goal(value)

    if normalized == "Lose Weight":
        return "lose_weight"
    if normalized == "BodyBuilding":
        return "gain_muscle"
    if normalized == "Endurance":
        return "endurance"

    return "strength"
