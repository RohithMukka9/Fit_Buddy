type ProgressAnalyticsProps = {
  analytics?: {
    weight_change_kg?: number;
    workout_consistency?: number;
    diet_consistency?: number;
    average_sleep?: number;
    average_energy?: number;
    current_streak?: number;
    best_week?: number;
    goal_progress_percent?: number;
    projected_goal_date?: string | null;
  };
};

export default function ProgressAnalytics({ analytics }: ProgressAnalyticsProps) {
  if (!analytics) {
    return null;
  }

  const weightChange = analytics.weight_change_kg ?? 0;
  const weightChangeText = `${weightChange > 0 ? "+" : ""}${weightChange.toFixed(1)} kg`;

  return (
    <section className="mt-8 rounded-3xl border border-white/10 bg-white/10 p-6 shadow-2xl">
      <h2 className="mb-6 text-2xl font-bold text-emerald-300">Progress Analytics</h2>

      <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-4">
        <div className="rounded-3xl border border-white/10 bg-white/10 p-5 shadow-sm">
          <div className="text-sm text-slate-300">Weight Change</div>
          <div className="mt-3 text-2xl font-bold text-white">{weightChangeText}</div>
          <div className="mt-2 text-sm text-slate-400">Since starting profile</div>
        </div>
        <div className="rounded-3xl border border-white/10 bg-white/10 p-5 shadow-sm">
          <div className="text-sm text-slate-300">Workout Consistency</div>
          <div className="mt-3 text-2xl font-bold text-white">{analytics.workout_consistency ?? 0}%</div>
          <div className="mt-2 text-sm text-slate-400">Average adherence</div>
        </div>
        <div className="rounded-3xl border border-white/10 bg-white/10 p-5 shadow-sm">
          <div className="text-sm text-slate-300">Diet Consistency</div>
          <div className="mt-3 text-2xl font-bold text-white">{analytics.diet_consistency ?? 0}%</div>
          <div className="mt-2 text-sm text-slate-400">Average meal adherence</div>
        </div>
        <div className="rounded-3xl border border-white/10 bg-white/10 p-5 shadow-sm">
          <div className="text-sm text-slate-300">Current Streak</div>
          <div className="mt-3 text-2xl font-bold text-white">{analytics.current_streak ?? 0}</div>
          <div className="mt-2 text-sm text-slate-400">Consecutive weeks ≥ 70%</div>
        </div>
      </div>

      <div className="mt-6 grid gap-4 md:grid-cols-2 xl:grid-cols-4">
        <div className="rounded-3xl border border-white/10 bg-white/10 p-5 shadow-sm">
          <div className="text-sm text-slate-300">Average Sleep</div>
          <div className="mt-3 text-2xl font-bold text-white">{analytics.average_sleep ?? 0} hrs</div>
          <div className="mt-2 text-sm text-slate-400">Across recorded check-ins</div>
        </div>
        <div className="rounded-3xl border border-white/10 bg-white/10 p-5 shadow-sm">
          <div className="text-sm text-slate-300">Average Energy</div>
          <div className="mt-3 text-2xl font-bold text-white">{analytics.average_energy ?? 0}</div>
          <div className="mt-2 text-sm text-slate-400">Energy level trend</div>
        </div>
        <div className="rounded-3xl border border-white/10 bg-white/10 p-5 shadow-sm">
          <div className="text-sm text-slate-300">Goal Progress</div>
          <div className="mt-3 text-2xl font-bold text-white">{analytics.goal_progress_percent ?? 0}%</div>
          <div className="mt-2 text-sm text-slate-400">Relative progress score</div>
        </div>
        <div className="rounded-3xl border border-white/10 bg-white/10 p-5 shadow-sm">
          <div className="text-sm text-slate-300">Projected Goal Date</div>
          <div className="mt-3 text-xl font-bold text-white">
            {analytics.projected_goal_date ?? "TBD"}
          </div>
          <div className="mt-2 text-sm text-slate-400">Based on recent trend</div>
        </div>
      </div>
    </section>
  );
}
