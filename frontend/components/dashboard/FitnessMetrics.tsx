import DashboardCard from "../DashboardCard";

export default function FitnessMetrics({ fitness_report }: any) {
  return (
    <div className="mb-10 grid gap-6 md:grid-cols-4">
      <DashboardCard title="BMI" value={fitness_report.bmi} />
      <DashboardCard title="BMR" value={fitness_report.bmr} />
      <DashboardCard title="TDEE" value={fitness_report.tdee} />
      <DashboardCard title="Goal Calories" value={fitness_report.goal_calories} />
    </div>
  );
}
