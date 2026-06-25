import WeightProgressChart from "../WeightProgressChart";
import AdherenceChart from "../AdherenceChart";

export default function ProgressSection({ trainerReport, checkins }: any) {
  const latestCheckin = checkins.length > 0 ? checkins[0] : null;

  return (
    <div className="rounded-3xl border border-white/10 bg-white/10 p-6 shadow-2xl">
      <h2 className="mb-4 text-2xl font-bold text-emerald-300">Progress</h2>

      {latestCheckin ? (
        <div className="mb-6 grid gap-5 md:grid-cols-4">
          <div className="rounded-xl bg-slate-950/60 p-4">
            <div className="text-sm text-slate-300">Starting Weight</div>
            <div className="font-bold text-white">{trainerReport.profile.weight_kg} kg</div>
          </div>
          <div className="rounded-xl bg-slate-950/60 p-4">
            <div className="text-sm text-slate-300">Latest Weight</div>
            <div className="font-bold text-white">{latestCheckin.current_weight} kg</div>
          </div>
          <div className="rounded-xl bg-slate-950/60 p-4">
            <div className="text-sm text-slate-300">Workout Adherence</div>
            <div className="font-bold text-white">{latestCheckin.workout_adherence}%</div>
          </div>
          <div className="rounded-xl bg-slate-950/60 p-4">
            <div className="text-sm text-slate-300">Diet Adherence</div>
            <div className="font-bold text-white">{latestCheckin.diet_adherence}%</div>
          </div>
        </div>
      ) : (
        <div className="mb-6 text-slate-300">No progress check-ins yet.</div>
      )}

      <div className="grid gap-6 lg:grid-cols-2">
        <div className="rounded-2xl bg-slate-950/60 p-5">
          <WeightProgressChart checkins={checkins} />
        </div>
        <div className="rounded-2xl bg-slate-950/60 p-5">
          <AdherenceChart checkins={checkins} />
        </div>
      </div>

      <div className="mt-6">
        <h3 className="mb-3 text-lg font-bold text-emerald-300">Recent Check-ins</h3>
        <div className="grid gap-3 md:grid-cols-2 lg:grid-cols-3">
          {checkins.slice(0,6).map((c:any)=> (
            <div key={c.id} className="rounded-xl bg-slate-950/60 p-4">
              <div className="font-bold text-white mb-1">Check-in #{c.id}</div>
              <div className="text-sm text-slate-300">Weight: {c.current_weight} kg</div>
              <div className="text-sm text-slate-300">Sleep: {c.sleep_hours} hrs</div>
              <div className="text-sm text-slate-300">Energy: {c.energy_level}</div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
