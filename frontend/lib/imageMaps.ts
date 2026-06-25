export const EXERCISE_FALLBACK_IMAGE = "/images/exercises/default-workout.png";
export const MEAL_FALLBACK_IMAGE = "/images/meals/default-meal.png";

const exerciseImageMap = [
  ["bench press", "/images/exercises/bench-press.png"],
  ["shoulder press", "/images/exercises/shoulder-press.png"],
  ["mountain climber", "/images/exercises/mountain-climbers.png"],
  ["jump rope", "/images/exercises/jump-rope.png"],
  ["push up", "/images/exercises/push-up.png"],
  ["squat", "/images/exercises/squat.png"],
  ["lunge", "/images/exercises/lunge.png"],
  ["deadlift", "/images/exercises/deadlift.png"],
  ["row", "/images/exercises/row.png"],
  ["plank", "/images/exercises/plank.png"],
  ["burpee", "/images/exercises/burpee.png"],
  ["band", "/images/exercises/resistance-band.png"],
  ["cardio", "/images/exercises/cardio.png"],
] as const;

const mealImageMap = [
  ["protein shake", "/images/meals/protein-shake.png"],
  ["vegetarian", "/images/meals/vegetarian-meal.png"],
  ["chicken", "/images/meals/chicken-bowl.png"],
  ["turkey", "/images/meals/turkey-sandwich.png"],
  ["salmon", "/images/meals/salmon.png"],
  ["yogurt", "/images/meals/greek-yogurt.png"],
  ["vegan", "/images/meals/vegan-bowl.png"],
  ["fruit", "/images/meals/fruit-nuts.png"],
  ["oats", "/images/meals/oats.png"],
  ["egg", "/images/meals/eggs.png"],
  ["fish", "/images/meals/fish-meal.png"],
  ["rice", "/images/meals/rice-bowl.png"],
] as const;

export function getExerciseImage(exerciseName: string): string {
  const normalizedName = exerciseName.toLowerCase();
  const match = exerciseImageMap.find(([keyword]) =>
    normalizedName.includes(keyword),
  );

  return match?.[1] ?? EXERCISE_FALLBACK_IMAGE;
}

export function getMealImage(mealText: string): string {
  const normalizedText = mealText.toLowerCase();
  const match = mealImageMap.find(([keyword]) =>
    normalizedText.includes(keyword),
  );

  return match?.[1] ?? MEAL_FALLBACK_IMAGE;
}
