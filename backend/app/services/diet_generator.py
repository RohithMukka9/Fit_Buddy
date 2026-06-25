from sqlalchemy import func

from app import models
from app.data.diet_data import (
    VEG_MEALS,
    VEGAN_MEALS,
    NON_VEG_MEALS,
)
from app.services.profile_normalization import (
    goal_key,
    normalize_goal,
    normalize_level,
)


def normalize_string(value):
    if value is None:
        return ''

    return str(value).strip().lower()


def normalize_goal_for_db(goal):
    return normalize_goal(goal)


def normalize_gender_for_db(gender):
    gender = normalize_string(gender)

    if gender == 'female':
        return 'Female'
    return 'Male'


def normalize_level_for_db(level):
    return normalize_level(level)


def normalize_diet_for_db(diet_preference):
    diet_preference = normalize_string(diet_preference)

    if diet_preference in {'non_veg', 'non-veg', 'nonveg', 'non vegetarian', 'non-vegetarian'}:
        return 'Non-Veg'
    if diet_preference in {'veg', 'vegetarian'}:
        return 'Vegetarian'
    if diet_preference == 'vegan':
        return 'Vegan'

    return diet_preference.title()


def parse_macro_target(target, total_calories):
    if not target:
        return None

    target = str(target).strip().lower()

    if target.endswith('g'):
        try:
            return float(target[:-1].strip())
        except ValueError:
            return None

    if target.endswith('%'):
        try:
            return round((float(target[:-1].strip()) / 100) * total_calories / 4, 1)
        except ValueError:
            return None

    if '/' in target:
        return None

    try:
        return float(target)
    except ValueError:
        return None


def build_macro_profile(weight_kg, goal_calories, goal, scaling):
    if scaling:
        protein = parse_macro_target(
            scaling.protein_target,
            goal_calories,
        )
        carbs = parse_macro_target(
            scaling.carb_target,
            goal_calories,
        )
        fats = parse_macro_target(
            scaling.fat_target,
            goal_calories,
        )

        if protein is not None and carbs is not None and fats is not None:
            return {
                'protein_g': round(protein, 1),
                'carbs_g': round(carbs, 1),
                'fats_g': round(fats, 1),
            }

    normalized_goal = goal_key(goal)
    if normalized_goal == 'gain_muscle':
        protein = weight_kg * 2.0
    elif normalized_goal == 'lose_weight':
        protein = weight_kg * 1.8
    else:
        protein = weight_kg * 1.6

    protein_calories = protein * 4
    fat_calories = goal_calories * 0.25
    fats = fat_calories / 9
    carb_calories = max(goal_calories - protein_calories - fat_calories, 0)
    carbs = carb_calories / 4

    return {
        'protein_g': round(protein, 1),
        'carbs_g': round(carbs, 1),
        'fats_g': round(fats, 1),
    }


def query_calorie_scaling(db, goal, gender, level):
    db_goal = normalize_goal_for_db(goal)
    db_gender = normalize_gender_for_db(gender)
    db_level = normalize_level_for_db(level)

    db_goals = [db_goal]

    candidates = []
    for g in db_goals:
        candidates.extend([
            (g, db_gender, db_level),
            (g, db_gender, None),
            (g, None, db_level),
            (g, None, None),
        ])

    for g, s, l in candidates:
        query = db.query(models.CalorieScaling).filter(
            models.CalorieScaling.goal == g
        )

        if s:
            query = query.filter(models.CalorieScaling.sex == s)

        if l:
            query = query.filter(models.CalorieScaling.level == l)

        result = query.first()
        if result:
            return result

    return None


def query_diet_plans(db, goal, gender, level, diet_variant):
    db_goal = normalize_goal_for_db(goal)
    db_gender = normalize_gender_for_db(gender)
    db_level = normalize_level_for_db(level)
    db_variant = normalize_diet_for_db(diet_variant)

    db_goals = [db_goal]

    fallback_filters = []
    for g in db_goals:
        fallback_filters.extend([
            (g, db_gender, db_level, db_variant),
            (g, db_gender, db_level, None),
            (g, db_gender, None, db_variant),
            (g, None, db_level, db_variant),
            (g, None, None, None),
        ])

    for g, s, l, v in fallback_filters:
        query = db.query(models.DietPlan).filter(
            models.DietPlan.goal == g
        )

        if s:
            query = query.filter(models.DietPlan.sex == s)

        if l:
            query = query.filter(models.DietPlan.level == l)

        if v:
            query = query.filter(models.DietPlan.diet_variant == v)

        rows = query.order_by(models.DietPlan.day_number, models.DietPlan.meal).all()
        if rows:
            return rows

    return []


def normalize_meal_type(meal):
    meal = normalize_string(meal)

    if meal in {'breakfast'}:
        return 'breakfast'
    if meal in {'lunch'}:
        return 'lunch'
    if meal in {'dinner'}:
        return 'dinner'
    if meal in {'snack', 'snacks', 'pre-workout', 'post-workout', 'pre workout', 'post workout'}:
        return 'snacks'

    return None


def format_meal_suggestion(row):
    food_items = str(row.food_items).strip()
    calories = row.calories
    protein = row.protein_g

    if not food_items:
        return None

    suffix = []
    if calories is not None:
        suffix.append(f"{calories} kcal")
    if protein is not None:
        suffix.append(f"{protein}g protein")

    if suffix:
        return f"{food_items} - {', '.join(suffix)}"

    return food_items


def format_meal_entry(row):
    food_items = str(row.food_items).strip()

    return {
        'food_items': food_items,
        'text': format_meal_suggestion(row) or food_items,
        'calories': row.calories or 0,
        'protein_g': row.protein_g or 0,
        'carbs_g': row.carbs_g or 0,
        'fats_g': row.fat_g or 0,
        'notes': row.notes,
    }


def build_meal_suggestions(rows):
    grouped = {
        'breakfast': [],
        'lunch': [],
        'dinner': [],
        'snacks': [],
    }

    if not rows:
        return grouped

    day_numbers = [row.day_number for row in rows if getattr(row, 'day_number', None) is not None]
    selected_day = 1 if 1 in day_numbers else (min(day_numbers) if day_numbers else None)

    selected_rows = [
        row for row in rows
        if selected_day is None or getattr(row, 'day_number', None) == selected_day
    ]

    seen = {
        'breakfast': set(),
        'lunch': set(),
        'dinner': set(),
        'snacks': set(),
    }

    for row in selected_rows:
        meal_type = normalize_meal_type(row.meal)
        if meal_type is None:
            continue

        suggestion = format_meal_suggestion(row)
        if not suggestion:
            continue

        food_items = str(row.food_items).strip().lower()
        if not food_items:
            continue

        if food_items in seen[meal_type]:
            continue

        if len(grouped[meal_type]) >= 5:
            continue

        seen[meal_type].add(food_items)
        grouped[meal_type].append(suggestion)

    return grouped


def build_daily_meal_suggestions(rows):
    days = {}

    for row in rows:
        meal_type = normalize_meal_type(row.meal)
        if meal_type is None:
            continue

        day_number = getattr(row, 'day_number', None) or 1
        day_name = getattr(row, 'day_name', None) or f"Day {day_number}"

        if day_number not in days:
            days[day_number] = {
                'day_number': day_number,
                'day_name': day_name,
                'meals': {
                    'breakfast': [],
                    'lunch': [],
                    'dinner': [],
                    'snacks': [],
                },
            }

        entry = format_meal_entry(row)
        if entry['food_items']:
            days[day_number]['meals'][meal_type].append(entry)

    return [
        days[key]
        for key in sorted(days)
    ]


def generate_meal_suggestions(diet_preference):
    diet_preference = normalize_string(diet_preference)

    if diet_preference == 'veg':
        return VEG_MEALS

    if diet_preference == 'vegan':
        return VEGAN_MEALS

    return NON_VEG_MEALS


def generate_diet_plan(
    weight_kg,
    goal,
    goal_calories,
    diet_preference,
    gender,
    experience_level,
    db,
):
    scaling = query_calorie_scaling(
        db,
        goal,
        gender,
        experience_level,
    )

    macros = build_macro_profile(
        weight_kg,
        goal_calories,
        goal,
        scaling,
    )

    diet_rows = query_diet_plans(
        db,
        goal,
        gender,
        experience_level,
        diet_preference,
    )

    if diet_rows:
        meals = build_meal_suggestions(diet_rows)
        daily_meals = build_daily_meal_suggestions(diet_rows)
        trainer_note = (
            "This diet plan is generated from the production nutrition knowledge base."
        )
    else:
        meals = generate_meal_suggestions(diet_preference)
        daily_meals = [
            {
                'day_number': 1,
                'day_name': 'Day 1',
                'meals': {
                    meal_type: [
                        {
                            'food_items': item,
                            'text': item,
                            'calories': 0,
                            'protein_g': 0,
                            'carbs_g': 0,
                            'fats_g': 0,
                            'notes': None,
                        }
                        for item in items
                    ]
                    for meal_type, items in meals.items()
                },
            }
        ]
        normalized_goal = goal_key(goal)

        if normalized_goal == 'lose_weight':
            trainer_note = (
                'Stay in a calorie deficit, eat higher protein, '
                'and focus on nutrient-dense foods for sustainable weight loss.'
            )
        elif normalized_goal == 'gain_muscle':
            trainer_note = (
                'Eat slightly above maintenance calories, prioritize protein, '
                'and recover well between training sessions.'
            )
        else:
            trainer_note = (
                'Maintain balanced meals and keep your nutrition consistent '
                'while supporting overall wellness.'
            )

    return {
        'daily_calories': goal_calories,
        'macros': macros,
        'meal_suggestions': meals,
        'daily_meal_suggestions': daily_meals,
        'trainer_note': trainer_note,
    }
