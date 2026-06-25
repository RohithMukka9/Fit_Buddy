import WorkoutTracker from "../WorkoutTracker";

export default function WorkoutPlanSection({ workoutPlan, workoutLocation, setWorkoutLocation }: any) {
  return (
    <div className="rounded-3xl border border-white/10 bg-white/10 p-6 shadow-2xl">
      <div className="mb-6 flex items-center justify-between">
        <h2 className="text-2xl font-bold text-emerald-300">Workout Plan</h2>
        <select value={workoutLocation} onChange={(e:any) => setWorkoutLocation(e.target.value)} className="rounded-xl border border-white/10 bg-slate-950/70 px-4 py-2 text-white outline-none">
          <option value="Gym">Gym</option>
          <option value="Home">Home</option>
        </select>
      </div>

      <div className="space-y-6">
        {workoutPlan?.weekly_schedule?.length > 0 ? (
          workoutPlan.weekly_schedule.map((day: any, index: number) => (
            <div key={index} className="rounded-2xl bg-slate-950/60 p-5">
              <div className="flex items-start justify-between gap-4">
                <div>
                  <h3 className="text-lg font-bold">{day.day} — {day.type}</h3>
                  <p className="text-sm text-slate-400">{day.focus}</p>
                </div>
                <div className="text-sm text-slate-300">{day.duration_min} min • {day.intensity}</div>
              </div>

              <div className="mt-4 space-y-3">
                {day.exercises?.map((exercise: any, exIndex: number) => (
                  <div key={exIndex} className="flex items-center justify-between gap-4 rounded-xl bg-white/5 p-3">
                    <div>
                      <div className="font-semibold">{exercise.name}</div>
                      <div className="text-xs text-slate-400">{exercise.coaching_cues}</div>
                    </div>
                    <div className="text-sm font-semibold text-emerald-300">{exercise.sets} × {exercise.reps}</div>
                  </div>
                ))}
              </div>

              <WorkoutTracker profileId={typeof window !== 'undefined' ? localStorage.getItem('profile_id') : null} day={day} location={workoutLocation} />
            </div>
          ))
        ) : (
          <div className="rounded-2xl bg-slate-950/60 p-5 text-slate-300">No workout plan found for this location.</div>
        )}
      </div>
    </div>
  );
}
