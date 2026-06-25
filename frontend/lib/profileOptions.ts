export const GOAL_OPTIONS = [
  ["Lose Weight", "Lose Weight"],
  ["BodyBuilding", "BodyBuilding"],
  ["Strength", "Strength"],
  ["Endurance", "Endurance"],
] as const;

export const LEVEL_OPTIONS = [
  ["Beginner", "Beginner"],
  ["Intermediate", "Intermediate"],
  ["Advanced", "Advanced"],
] as const;

export const DIET_OPTIONS = [
  ["non_veg", "Non-Vegetarian"],
  ["veg", "Vegetarian"],
  ["vegan", "Vegan"],
] as const;

export const WORKOUT_DAY_OPTIONS = [
  ["3", "3 days"],
  ["4", "4 days"],
  ["5", "5 days"],
  ["6", "6 days"],
] as const;

export function labelizeProfileValue(value: string | number | null | undefined) {
  if (value === null || value === undefined) {
    return "";
  }

  const text = String(value);

  if (text === "non_veg") {
    return "Non-Vegetarian";
  }

  return text
    .replace(/_/g, " ")
    .split(" ")
    .filter(Boolean)
    .map((word) => word.charAt(0).toUpperCase() + word.slice(1))
    .join(" ");
}

export function targetWeightForGoal(goal: string, weightKg: number) {
  if (goal === "Lose Weight") {
    return Math.max(1, weightKg - 5);
  }

  if (goal === "BodyBuilding") {
    return weightKg + 5;
  }

  return weightKg;
}
