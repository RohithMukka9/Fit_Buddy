type TrainerFeedbackProps = {
  trainerReport: any;
  checkins: any[];
};

export default function TrainerFeedback({
  trainerReport,
  checkins,
}: TrainerFeedbackProps) {
  if (checkins.length === 0) {
    return (
      <div className="mt-10 rounded-3xl border border-emerald-400/20 bg-emerald-400/10 p-8 shadow-2xl">
        <h2 className="text-3xl font-bold text-emerald-300">
          Trainer Feedback
        </h2>

        <p className="mt-4 text-slate-300">
          Submit your first weekly check-in so your trainer can start giving progress-based feedback.
        </p>
      </div>
    );
  }

  const latestCheckin = checkins[0];

  const weightChange =
    latestCheckin.current_weight - trainerReport.profile.weight_kg;

  const feedback: string[] = [];

  if (weightChange < -1) {
    feedback.push("Great progress. You are losing weight steadily.");
  } else if (weightChange > 1) {
    feedback.push("Your weight has increased. Review your calorie intake and activity.");
  } else {
    feedback.push("Your weight is mostly stable. Keep tracking for better trend analysis.");
  }

  if (latestCheckin.workout_adherence >= 80) {
    feedback.push("Workout consistency is strong. Keep following the plan.");
  } else {
    feedback.push("Workout consistency needs improvement. Try reducing missed sessions.");
  }

  if (latestCheckin.diet_adherence >= 80) {
    feedback.push("Diet adherence looks good. Keep your meals consistent.");
  } else {
    feedback.push("Diet adherence needs attention. Simplify your meals and avoid over-restriction.");
  }

  if (latestCheckin.sleep_hours >= 7) {
    feedback.push("Sleep is supporting your recovery well.");
  } else {
    feedback.push("Sleep is low. Recovery and fat loss may slow down.");
  }

  return (
    <div className="mt-10 rounded-3xl border border-emerald-400/20 bg-emerald-400/10 p-8 shadow-2xl">
      <h2 className="text-3xl font-bold text-emerald-300">
        Trainer Feedback
      </h2>

      <p className="mt-3 text-slate-300">
        Based on your latest check-in, here is your coach summary.
      </p>

      <div className="mt-6 space-y-3">
        {feedback.map((item, index) => (
          <div
            key={index}
            className="rounded-2xl bg-slate-950/60 p-4 text-slate-200"
          >
            ✅ {item}
          </div>
        ))}
      </div>
    </div>
  );
}