"use client";

import { apiUrl } from "@/lib/api";
import { useEffect, useState, type ChangeEvent } from "react";
import { useRouter } from "next/navigation";
import AppRail from "@/components/AppRail";
import MappedImage from "@/components/MappedImage";
import {
  EXERCISE_FALLBACK_IMAGE,
  getExerciseImage,
} from "@/lib/imageMaps";

type ExerciseInput = {
  completed?: boolean;
  actual_sets?: string;
  actual_reps?: string;
  notes?: string;
};

export default function WorkoutsPage() {
  const router = useRouter();
  const [workoutPlan, setWorkoutPlan] = useState<any>(null);
  const [location, setLocation] = useState("Gym");
  const [profileId, setProfileId] = useState<number | null>(null);
  const [workoutSessions, setWorkoutSessions] = useState<any[]>([]);
  const [wearableDetection, setWearableDetection] = useState<any>(null);
  const [completedDays, setCompletedDays] = useState<Record<string, boolean>>({});
  const [editingDays, setEditingDays] = useState<Record<string, boolean>>({});
  const [exerciseInputs, setExerciseInputs] = useState<Record<string, ExerciseInput>>({});
  const [savingDay, setSavingDay] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    async function loadWorkouts() {
      const token = localStorage.getItem("token");

      if (!token) {
        router.push("/signin");
        return;
      }

      try {
        setError("");
        const meResponse = await fetch(apiUrl(`/me?token=${token}`));

        if (!meResponse.ok) {
          localStorage.removeItem("token");
          localStorage.removeItem("profile_id");
          router.push("/signin");
          return;
        }

        const meData = await meResponse.json();
        localStorage.setItem("profile_id", String(meData.id));
        setProfileId(meData.id);

        const reportResponse = await fetch(
          apiUrl(`/trainer-report/${meData.id}`),
        );

        if (!reportResponse.ok) {
          throw new Error("Could not load workout plan.");
        }

        const reportData = await reportResponse.json();
        setWorkoutPlan(reportData.workout_plan);
        setWearableDetection(reportData.wearable_workout_detection || null);

        const sessionsResponse = await fetch(
          apiUrl(`/workout-sessions/${meData.id}`),
        );

        if (sessionsResponse.ok) {
          const sessions = await sessionsResponse.json();
          setWorkoutSessions(sessions);
          hydrateSessionState(reportData.workout_plan?.weekly_schedule || [], sessions);
        }
      } catch (loadError) {
        console.error("Workout load error:", loadError);
        setError("Could not load your workout plan. Check that the backend is running and your profile has a goal and level.");
      } finally {
        setLoading(false);
      }
    }

    loadWorkouts();
  }, [router]);

  function hydrateSessionState(schedule: any[], sessions: any[]) {
    const nextCompletedDays: Record<string, boolean> = {};
    const nextInputs: Record<string, ExerciseInput> = {};

    schedule.forEach((day, dayIndex) => {
      const dayKey = getDayKey(day, dayIndex);
      const session = [...sessions].find(
        (item) => item.status === "completed" && item.workout_day === day.day,
      );

      if (!session) {
        return;
      }

      nextCompletedDays[dayKey] = true;

      (day.exercises || []).forEach((exercise: any, exerciseIndex: number) => {
        const log = (session.exercises || []).find(
          (item: any) => item.exercise_name === exercise.name,
        );

        if (!log) {
          return;
        }

        nextInputs[`${dayKey}-${exerciseIndex}`] = {
          completed: Boolean(log.completed),
          actual_sets: String(log.actual_sets ?? log.sets ?? exercise.sets ?? ""),
          actual_reps: String(log.actual_reps ?? log.reps ?? exercise.reps ?? ""),
          notes: log.notes || "",
        };
      });
    });

    setCompletedDays(nextCompletedDays);
    setExerciseInputs(nextInputs);
  }

  async function handleLocationChange(event: ChangeEvent<HTMLSelectElement>) {
    const selectedLocation = event.target.value;
    setLocation(selectedLocation);

    const storedProfileId = localStorage.getItem("profile_id");
    if (!storedProfileId) return;

    const response = await fetch(
      apiUrl(`/workout-plan/${storedProfileId}?location=${selectedLocation}`),
    );
    const data = await response.json();
    const nextPlan = data?.workout_plan || data;

    if (response.ok && nextPlan?.weekly_schedule) {
      setWorkoutPlan(nextPlan);
      setWearableDetection(data?.wearable_workout_detection || null);
      hydrateSessionState(nextPlan.weekly_schedule || [], workoutSessions);
      setEditingDays({});
    }
  }

  function updateExerciseInput(dayKey: string, exerciseIndex: number, key: keyof ExerciseInput, value: any) {
    const inputKey = `${dayKey}-${exerciseIndex}`;
    setExerciseInputs((current) => ({
      ...current,
      [inputKey]: {
        ...current[inputKey],
        [key]: value,
      },
    }));
  }

  async function saveWorkout(day: any, dayIndex: number) {
    const storedProfileId = profileId ?? Number(localStorage.getItem("profile_id"));
    if (!storedProfileId) return;

    const dayKey = getDayKey(day, dayIndex);
    setSavingDay(dayKey);

    const payload = {
      profile_id: storedProfileId,
      workout_day: day.day,
      workout_type: day.type || "Training Day",
      location,
      workout_date: new Date().toISOString().slice(0, 10),
      exercises: (day.exercises || []).map((exercise: any, exerciseIndex: number) => {
        const input = exerciseInputs[`${dayKey}-${exerciseIndex}`] || {};
        return {
          name: exercise.name,
          sets: Number(exercise.sets || 0),
          reps: String(exercise.reps || ""),
          actual_sets: input.actual_sets ? Number(input.actual_sets) : Number(exercise.sets || 0),
          actual_reps: input.actual_reps || String(exercise.reps || ""),
          completed: Boolean(input.completed),
          notes: input.notes || "",
        };
      }),
    };

    try {
      const response = await fetch(apiUrl("/workout-sessions/complete-day"), {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify(payload),
      });

      if (response.ok) {
        const savedSession = await response.json();
        setWorkoutSessions((current) => [
          savedSession,
          ...current.filter(
            (session) =>
              !(
                session.workout_day === savedSession.workout_day &&
                session.workout_date === savedSession.workout_date &&
                session.location === savedSession.location
              ),
          ),
        ]);
        setCompletedDays((current) => ({ ...current, [dayKey]: true }));
        setEditingDays((current) => ({ ...current, [dayKey]: false }));
      }
    } finally {
      setSavingDay(null);
    }
  }

  if (loading) {
    return (
      <main className="flex min-h-screen items-center justify-center bg-[#0a0a0a] text-white">
        Loading workouts...
      </main>
    );
  }

	  const schedule = workoutPlan?.weekly_schedule || [];
	  const adaptiveWorkout = workoutPlan?.adaptive_workout;
	  const focusedDayIndex =
	    location === "Home" ? getFocusedWorkoutDayIndex(schedule, completedDays) : -1;

  return (
    <main className="min-h-screen bg-[#0a0a0a] text-[#e5e2e1]">
      <AppRail active="workouts" />
      <section className="min-h-screen px-4 py-8 pb-24 md:ml-28 md:px-8">
        <div className="mx-auto max-w-7xl">
          <header className="mb-8 flex flex-col gap-4 md:flex-row md:items-end md:justify-between">
            <div>
              <h1 className="text-4xl font-black text-white md:text-5xl">
                Workout Plan
              </h1>
              <p className="mt-2 text-[#c5c9ac]">
                {location === "Home" && focusedDayIndex >= 0
                  ? `Home mode is focused on ${schedule[focusedDayIndex]?.day || "today's workout"}. Other days stay blurred so your week order remains intact.`
                  : workoutPlan?.plan_name || "Your current training schedule"}
              </p>
            </div>
            <select
              value={location}
              onChange={handleLocationChange}
              className="rounded-xl border border-white/10 bg-[#201f1f] px-4 py-3 text-white outline-none focus:border-[#caf300]"
            >
              <option value="Gym">Gym</option>
              <option value="Home">Home</option>
            </select>
          </header>

	          <section className="mb-5 rounded-2xl border border-[#caf300]/20 bg-[#caf300]/10 p-5 text-sm text-[#e5e2e1] shadow-2xl">
            <div className="flex items-start gap-3">
              <span className="material-symbols-rounded text-3xl text-[#caf300]">self_improvement</span>
              <div>
                <h2 className="font-black text-[#caf300]">Warm up and cool down</h2>
                <p className="mt-1 text-[#c5c9ac]">
                  {workoutPlan?.warmup_guidance ||
                    "Warm up with stretching, mobility, or basic low-intensity exercises for 15-30 minutes before training. Cool down after the workout."}
                </p>
              </div>
            </div>
	          </section>

	          <AdaptiveWorkoutBanner adaptiveWorkout={adaptiveWorkout} />

	          <WearableDetectionBanner detection={wearableDetection} />

	          <WeeklyProgress schedule={schedule} inputs={exerciseInputs} />

          {error && (
            <section className="mb-5 rounded-2xl border border-red-400/30 bg-red-500/10 p-5 text-red-100">
              {error}
            </section>
          )}

          {!error && schedule.length === 0 && (
            <section className="rounded-2xl border border-[#f97316]/30 bg-[#f97316]/10 p-8 text-center shadow-2xl">
              <span className="material-symbols-rounded text-4xl text-[#f97316]">
                fitness_center
              </span>
              <h2 className="mt-3 text-2xl font-black text-white">
                No workout days found
              </h2>
              <p className="mx-auto mt-2 max-w-2xl text-sm leading-6 text-[#c5c9ac]">
                Your profile is loaded, but no matching workout template was returned.
                Update your profile goal and level, then refresh this page.
              </p>
            </section>
          )}

	          <div className="grid gap-5 lg:grid-cols-2">
	            {adaptiveWorkout?.recovery_workout && (
	              <RecoveryWorkoutCard recoveryWorkout={adaptiveWorkout.recovery_workout} />
	            )}
	            {schedule.map((day: any, index: number) => {
              const dayKey = getDayKey(day, index);
              const unlocked = isDayUnlocked(schedule, index, completedDays);
              const focusLocked = location === "Home" && index !== focusedDayIndex;

              return (
                <WorkoutDayCard
                  key={dayKey}
                  day={day}
                  index={index}
                  locked={!unlocked || focusLocked}
                  lockedReason={
                    focusLocked
                      ? "Home mode is focused on your current unlocked workout day."
                      : "Complete the previous day to unlock this workout."
                  }
                  completed={Boolean(completedDays[dayKey])}
                  editing={Boolean(editingDays[dayKey])}
                  inputs={exerciseInputs}
                  saving={savingDay === dayKey}
                  onInput={updateExerciseInput}
                  onEdit={() => setEditingDays((current) => ({ ...current, [dayKey]: true }))}
                  onSave={() => saveWorkout(day, index)}
                />
              );
            })}
          </div>
        </div>
      </section>
    </main>
  );
}

function WeeklyProgress({
  schedule,
  inputs,
}: {
  schedule: any[];
  inputs: Record<string, ExerciseInput>;
}) {
  const totals = countExercises(schedule, inputs);

  return (
    <section className="mb-5 rounded-2xl border border-white/10 bg-[#121212]/70 p-5 shadow-2xl">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h2 className="text-xl font-black text-white">Workout completion</h2>
          <p className="text-sm text-[#c5c9ac]">
            Progress is based only on checked exercises, not on pressing Complete Workout.
          </p>
        </div>
        <p className="text-2xl font-black text-[#caf300]">
          {totals.completed} / {totals.total} exercises
        </p>
      </div>
      <div className="mt-4 h-3 overflow-hidden rounded-full bg-[#353534]">
        <div className="h-full rounded-full bg-[#caf300]" style={{ width: `${totals.percent}%` }} />
      </div>
    </section>
  );
}

function AdaptiveWorkoutBanner({ adaptiveWorkout }: { adaptiveWorkout: any }) {
  if (!adaptiveWorkout) {
    return null;
  }

  const status = adaptiveWorkout.readiness_status;
  const color =
    status === "green" ? "#4edea3" : status === "red" ? "#fb7185" : "#facc15";

  return (
    <section
      className="mb-5 rounded-2xl border p-5 text-sm shadow-2xl"
      style={{
        borderColor: `${color}55`,
        backgroundColor: `${color}12`,
      }}
    >
      <div className="flex flex-col gap-4 md:flex-row md:items-start md:justify-between">
        <div className="flex items-start gap-3">
          <span className="material-symbols-rounded text-3xl" style={{ color }}>
            offline_bolt
          </span>
          <div>
            <h2 className="text-lg font-black text-white">
              {adaptiveWorkout.readiness_label || "Adaptive workout guidance"}
            </h2>
            <p className="mt-1 text-[#c5c9ac]">
              {adaptiveWorkout.intensity_note ||
                "Sync a wearable to unlock adaptive training guidance."}
            </p>
            {adaptiveWorkout.reason && (
              <p className="mt-2 text-xs font-bold uppercase tracking-wide text-[#8f9378]">
                Reason: {adaptiveWorkout.reason}
              </p>
            )}
          </div>
        </div>
        <div className="rounded-xl border border-white/10 bg-black/25 px-4 py-3 text-center">
          <p className="text-xs font-bold uppercase tracking-wide text-[#c5c9ac]">
            Volume
          </p>
          <p className="text-2xl font-black" style={{ color }}>
            {adaptiveWorkout.volume_adjustment_percent > 0 ? "+" : ""}
            {adaptiveWorkout.volume_adjustment_percent ?? 0}%
          </p>
        </div>
      </div>
    </section>
  );
}

function WearableDetectionBanner({ detection }: { detection: any }) {
  if (!detection) {
    return null;
  }

  const autoCompleted = detection.auto_completed || [];
  const pending = detection.pending_confirmation || [];

  if (autoCompleted.length === 0 && pending.length === 0) {
    return null;
  }

  return (
    <section className="mb-5 rounded-2xl border border-[#f97316]/30 bg-[#f97316]/10 p-5 shadow-2xl">
      <div className="flex items-start gap-3">
        <span className="material-symbols-rounded text-3xl text-[#f97316]">
          sensors
        </span>
        <div className="min-w-0 flex-1">
          <h2 className="text-lg font-black text-white">
            Wearable workout detection
          </h2>
          <p className="mt-1 text-sm leading-6 text-[#c5c9ac]">
            High-confidence wearable workouts can auto-complete today&apos;s
            current Fit Buddy workout. Medium-confidence workouts are shown here
            for review.
          </p>

          {autoCompleted.length > 0 && (
            <div className="mt-4 rounded-xl border border-[#4edea3]/30 bg-[#4edea3]/10 p-4">
              <p className="font-black text-[#8ff8c8]">
                Auto-completed {autoCompleted.length} workout
                {autoCompleted.length === 1 ? "" : "s"}
              </p>
              {autoCompleted.map((item: any, index: number) => (
                <p key={`${item.started_at}-${index}`} className="mt-1 text-sm text-[#c5c9ac]">
                  {item.workout_type || "Workout"} • {formatOptionalNumber(item.duration_minutes)} min • {item.reason}
                </p>
              ))}
            </div>
          )}

          {pending.length > 0 && (
            <div className="mt-4 grid gap-3 md:grid-cols-2">
              {pending.slice(0, 4).map((item: any, index: number) => (
                <div
                  key={`${item.started_at}-${index}`}
                  className="rounded-xl border border-white/10 bg-black/25 p-4"
                >
                  <p className="font-black text-white">
                    {item.workout_type || "Detected workout"}
                  </p>
                  <p className="mt-1 text-sm text-[#c5c9ac]">
                    {formatOptionalNumber(item.duration_minutes)} min • {formatOptionalNumber(item.calories)} kcal
                  </p>
                  <p className="mt-2 text-xs font-bold uppercase tracking-wide text-[#8f9378]">
                    {item.confidence} confidence: {item.reason}
                  </p>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </section>
  );
}

function RecoveryWorkoutCard({ recoveryWorkout }: { recoveryWorkout: any }) {
  return (
    <section className="rounded-2xl border border-[#fb7185]/40 bg-[#fb7185]/10 p-5 shadow-2xl lg:col-span-2">
      <div className="flex flex-col gap-2 md:flex-row md:items-center md:justify-between">
        <div>
          <p className="text-sm font-bold uppercase tracking-wide text-[#fb7185]">
            Recovery replacement
          </p>
          <h2 className="mt-1 text-2xl font-black text-white">
            {recoveryWorkout.type || "Recovery / Mobility"}
          </h2>
        </div>
        <span className="rounded-full bg-[#fb7185]/15 px-4 py-2 text-sm font-black text-[#fecdd3]">
          {recoveryWorkout.duration_min || 30} min
        </span>
      </div>
      <div className="mt-5 grid gap-3 md:grid-cols-2">
        {(recoveryWorkout.exercises || []).map((exercise: any, index: number) => (
          <div
            key={`${exercise.name}-${index}`}
            className="rounded-xl border border-white/10 bg-black/25 p-4"
          >
            <p className="font-black text-white">{exercise.name}</p>
            <p className="mt-1 text-sm text-[#c5c9ac]">
              {exercise.sets} x {exercise.reps}
            </p>
            {exercise.notes && (
              <p className="mt-2 text-xs leading-5 text-[#8f9378]">
                {exercise.notes}
              </p>
            )}
          </div>
        ))}
      </div>
    </section>
  );
}

function formatOptionalNumber(value: any) {
  if (value === null || value === undefined || Number.isNaN(Number(value))) {
    return "0";
  }

  return String(Math.round(Number(value)));
}

function WorkoutDayCard({
  day,
  index,
  locked,
  lockedReason,
  completed,
  editing,
  inputs,
  saving,
  onInput,
  onEdit,
  onSave,
}: {
  day: any;
  index: number;
  locked: boolean;
  lockedReason: string;
  completed: boolean;
  editing: boolean;
  inputs: Record<string, ExerciseInput>;
  saving: boolean;
  onInput: (dayKey: string, exerciseIndex: number, key: keyof ExerciseInput, value: any) => void;
  onEdit: () => void;
  onSave: () => void;
}) {
  const dayKey = getDayKey(day, index);
  const exercises = day.exercises || [];
  const dayTotals = countDayExercises(day, index, inputs);
  const readOnly = locked || (completed && !editing);

  return (
    <section
      className={`rounded-2xl border border-white/10 bg-[#121212]/70 p-5 shadow-2xl backdrop-blur-xl transition ${
        locked ? "opacity-45 grayscale" : completed && !editing ? "opacity-75" : ""
      }`}
    >
      <div className="flex items-start justify-between gap-4">
        <div>
          <p className="text-sm font-bold text-[#caf300]">{day.day}</p>
          <h2 className="mt-1 text-xl font-black text-white sm:text-2xl">
            {day.type || "Training Day"}
          </h2>
          <p className="mt-2 text-sm text-[#c5c9ac]">
            {locked
              ? lockedReason
              : day.focus_description || "Focused training session"}
          </p>
        </div>
        <span className="rounded-full bg-[#caf300]/10 px-3 py-1 text-xs font-bold text-[#caf300]">
          {day.duration_min || 45} min
        </span>
      </div>

      <div className="mt-4">
        <div className="mb-2 flex justify-between text-xs font-bold text-[#c5c9ac]">
          <span>{dayTotals.percent}% exercises checked</span>
          {completed && <span className="text-[#caf300]">Workout completed</span>}
        </div>
        <div className="h-2 overflow-hidden rounded-full bg-[#353534]">
          <div className="h-full rounded-full bg-[#caf300]" style={{ width: `${dayTotals.percent}%` }} />
        </div>
      </div>

      <div className="mt-5 space-y-3">
        {exercises.map((exercise: any, exerciseIndex: number) => {
          const inputKey = `${dayKey}-${exerciseIndex}`;
          const input = inputs[inputKey] || {};
          const checked = Boolean(input.completed);

          return (
            <div
              key={`${exercise.name}-${exerciseIndex}`}
              className={`rounded-xl border border-white/10 bg-black/30 p-3 transition ${
                checked && completed && !editing ? "opacity-45 blur-[1px]" : ""
              }`}
            >
              <div className="flex min-w-0 items-center gap-4">
                <input
                  type="checkbox"
                  disabled={readOnly}
                  checked={checked}
                  onChange={(event) =>
                    onInput(dayKey, exerciseIndex, "completed", event.target.checked)
                  }
                  className="h-5 w-5 shrink-0 accent-[#caf300] disabled:cursor-not-allowed"
                />
                <MappedImage
                  src={getExerciseImage(exercise.name || "")}
                  alt={exercise.name || "Workout exercise"}
                  fallbackSrc={EXERCISE_FALLBACK_IMAGE}
                  className="h-16 w-16 shrink-0 rounded-xl border border-white/10 bg-[#1c1b1b] object-cover sm:h-20 sm:w-20"
                />
                <div className="min-w-0">
                  <p className="truncate font-bold text-white">{exercise.name}</p>
                  <p className="mt-1 line-clamp-2 text-sm text-[#c5c9ac]">
                    {exercise.notes || exercise.muscle_group || "Exercise"}
                  </p>
                </div>
              </div>

              <div className="mt-3 grid gap-3 sm:grid-cols-[1fr_1fr_auto] sm:items-center">
                <label className="text-xs font-bold text-[#c5c9ac]">
                  Actual sets
                  <input
                    type="number"
                    min="0"
                    disabled={readOnly}
                    value={input.actual_sets ?? exercise.sets ?? ""}
                    onChange={(event) =>
                      onInput(dayKey, exerciseIndex, "actual_sets", event.target.value)
                    }
                    className="mt-1 w-full rounded-lg border border-white/10 bg-[#111418] px-3 py-2 text-sm text-white outline-none focus:border-[#caf300]/60 disabled:opacity-60"
                  />
                </label>
                <label className="text-xs font-bold text-[#c5c9ac]">
                  Actual reps/duration
                  <input
                    disabled={readOnly}
                    value={input.actual_reps ?? exercise.reps ?? ""}
                    onChange={(event) =>
                      onInput(dayKey, exerciseIndex, "actual_reps", event.target.value)
                    }
                    className="mt-1 w-full rounded-lg border border-white/10 bg-[#111418] px-3 py-2 text-sm text-white outline-none focus:border-[#caf300]/60 disabled:opacity-60"
                  />
                </label>
                <span className="rounded-lg bg-[#caf300]/10 px-3 py-2 text-sm font-bold text-[#caf300]">
                  Plan: {exercise.sets} x {exercise.reps}
                </span>
              </div>
            </div>
          );
        })}
      </div>

      <div className="mt-5 grid gap-3 sm:grid-cols-2">
        <button
          type="button"
          onClick={onSave}
          disabled={saving || locked || (completed && !editing) || exercises.length === 0}
          className="rounded-xl bg-[#caf300] px-5 py-3 font-black text-[#171e00] transition hover:bg-[#d8ff2a] disabled:cursor-not-allowed disabled:opacity-50"
        >
          {saving ? "Saving..." : completed && editing ? "Save update" : "Complete workout"}
        </button>
        <button
          type="button"
          onClick={onEdit}
          disabled={locked || !completed || editing}
          className="rounded-xl border border-white/10 bg-white/5 px-5 py-3 font-black text-white transition hover:border-[#caf300]/40 disabled:cursor-not-allowed disabled:opacity-50"
        >
          Update
        </button>
      </div>
    </section>
  );
}

function getDayKey(day: any, index: number) {
  return `${day.day || "Day"}-${index}`;
}

function isDayUnlocked(schedule: any[], index: number, completedDays: Record<string, boolean>) {
  if (index === 0) {
    return true;
  }

  const previousDay = schedule[index - 1];
  return Boolean(completedDays[getDayKey(previousDay, index - 1)]);
}

function getFocusedWorkoutDayIndex(schedule: any[], completedDays: Record<string, boolean>) {
  const nextUnlockedIndex = schedule.findIndex((day, index) => {
    const dayKey = getDayKey(day, index);
    return isDayUnlocked(schedule, index, completedDays) && !completedDays[dayKey];
  });

  if (nextUnlockedIndex >= 0) {
    return nextUnlockedIndex;
  }

  for (let index = schedule.length - 1; index >= 0; index -= 1) {
    if (completedDays[getDayKey(schedule[index], index)]) {
      return index;
    }
  }

  return schedule.length > 0 ? 0 : -1;
}

function countDayExercises(day: any, index: number, inputs: Record<string, ExerciseInput>) {
  const dayKey = getDayKey(day, index);
  const total = (day.exercises || []).length;
  const completed = (day.exercises || []).filter(
    (_: any, exerciseIndex: number) => inputs[`${dayKey}-${exerciseIndex}`]?.completed,
  ).length;

  return {
    total,
    completed,
    percent: total ? Math.round((completed / total) * 100) : 0,
  };
}

function countExercises(schedule: any[], inputs: Record<string, ExerciseInput>) {
  const totals = schedule.reduce(
    (acc, day, index) => {
      const dayTotals = countDayExercises(day, index, inputs);
      return {
        total: acc.total + dayTotals.total,
        completed: acc.completed + dayTotals.completed,
      };
    },
    { total: 0, completed: 0 },
  );

  return {
    ...totals,
    percent: totals.total ? Math.round((totals.completed / totals.total) * 100) : 0,
  };
}


