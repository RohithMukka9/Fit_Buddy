import MacroCard from "../MacroCard";
import MealSection from "../MealSection";

export default function DietPlanSection({ diet_plan }: any) {
  return (
    <div className="rounded-3xl border border-white/10 bg-white/10 p-6 shadow-2xl">
      <h2 className="mb-4 text-2xl font-bold text-emerald-300">Diet Plan</h2>

      <div className="mb-6 grid grid-cols-3 gap-4">
        <MacroCard title="Protein" value={`${diet_plan.macros.protein_g}g`} />
        <MacroCard title="Carbs" value={`${diet_plan.macros.carbs_g}g`} />
        <MacroCard title="Fats" value={`${diet_plan.macros.fats_g}g`} />
      </div>

      <div className="space-y-4">
        <MealSection title="Breakfast" meals={diet_plan.meal_suggestions.breakfast} />
        <MealSection title="Lunch" meals={diet_plan.meal_suggestions.lunch} />
        <MealSection title="Dinner" meals={diet_plan.meal_suggestions.dinner} />
        <MealSection title="Snacks" meals={diet_plan.meal_suggestions.snacks} />
      </div>
    </div>
  );
}
