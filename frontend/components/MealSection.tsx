type MealSectionProps = {
  title: string;
  meals: string[];
};

export default function MealSection({ title, meals }: MealSectionProps) {
  return (
    <div>
      <h4 className="mb-3 text-xl font-bold text-white">
        {title}
      </h4>

      <div className="space-y-2">
        {meals.map((meal, index) => (
          <div
            key={index}
            className="rounded-xl bg-slate-900/60 p-3 text-slate-300"
          >
            🍽️ {meal}
          </div>
        ))}
      </div>
    </div>
  );
}