def generate_adaptive_recommendations(
    current_weight,
    previous_weight,
    sleep_hours,
    energy_level,
    workout_completion,
    diet_adherence
):

    recommendations = []

    weight_change = previous_weight - current_weight

    # Weight loss too fast
    if weight_change > 2:
        recommendations.append(
            "You are losing weight too quickly. Increase calories slightly and reduce cardio."
        )

    # No progress
    elif weight_change < 0.2:
        recommendations.append(
            "Progress is slow. Slightly reduce calories or increase activity."
        )

    # Low sleep
    if sleep_hours < 6:
        recommendations.append(
            "Sleep is low. Recovery and muscle growth may suffer."
        )

    # Low energy
    if energy_level < 5:
        recommendations.append(
            "Energy levels are low. Consider improving recovery and nutrition."
        )

    # Poor workout adherence
    if workout_completion < 60:
        recommendations.append(
            "Workout consistency is low. Reduce workout difficulty and focus on consistency."
        )

    # Poor diet adherence
    if diet_adherence < 60:
        recommendations.append(
            "Diet adherence is low. Simplify meal planning and avoid strict dieting."
        )

    if len(recommendations) == 0:
        recommendations.append(
            "Excellent progress. Continue the current plan consistently."
        )

    return recommendations