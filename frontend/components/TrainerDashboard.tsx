"use client";

import { apiUrl } from "@/lib/api";
import Link from "next/link";
import { useEffect, useMemo, useState } from "react";
import AppRail from "@/components/AppRail";

type TrainerDashboardProps = {
  trainerReport: any;
  checkins: any[];
  profileId: number | null;
  onLogout: () => void;
};

export default function TrainerDashboard({
  trainerReport,
  checkins,
  profileId,
  onLogout,
}: TrainerDashboardProps) {
  const [periodDays, setPeriodDays] = useState(7);
  const [dashboardSummary, setDashboardSummary] = useState<any>(null);
  const [notificationsOpen, setNotificationsOpen] = useState(false);
  const profile = trainerReport.profile;
  const fitness = trainerReport.fitness_report;
  const diet = trainerReport.diet_plan;
  const analytics = trainerReport.progress_analytics || {};
  const workoutPlan = trainerReport.workout_plan;
  const firstWorkoutDay = workoutPlan?.weekly_schedule?.[0];
  const wearableSummary =
    dashboardSummary?.wearable_summary ?? trainerReport.wearable_summary;
  const adaptiveWorkout =
    dashboardSummary?.adaptive_workout ??
    trainerReport.adaptive_workout ??
    workoutPlan?.adaptive_workout;
  const adaptiveDiet =
    dashboardSummary?.adaptive_diet ??
    trainerReport.adaptive_diet ??
    trainerReport.diet_plan?.adaptive_diet;
  const dashboardMode =
    dashboardSummary?.dashboard_mode ?? trainerReport.dashboard_mode;
  const habitInsights =
    dashboardSummary?.habit_insights ?? trainerReport.habit_insights ?? [];
  const smartNotifications =
    dashboardSummary?.smart_notifications ?? trainerReport.smart_notifications ?? [];

  useEffect(() => {
    if (!profileId) {
      return;
    }

    async function loadDashboardSummary() {
      const response = await fetch(
        apiUrl(`/dashboard-summary/${profileId}?period_days=${periodDays}`),
      );

      if (response.ok) {
        setDashboardSummary(await response.json());
      }
    }

    void loadDashboardSummary();
  }, [periodDays, profileId]);

  const proteinTarget = Number(
    dashboardSummary?.nutrition_targets?.protein_g ?? diet?.macros?.protein_g ?? 0,
  );
  const caloriesTarget = Number(
    adaptiveDiet?.applied
      ? adaptiveDiet.final_calories
      : dashboardSummary?.nutrition_targets?.calories ?? fitness?.goal_calories ?? diet?.daily_calories ?? 0,
  );
  const caloriesNow = Number(dashboardSummary?.today_summary?.calories?.current ?? 0);
  const proteinNow = Number(dashboardSummary?.today_summary?.protein?.current ?? 0);
  const waterNow = Number(dashboardSummary?.today_summary?.water?.current ?? 0);
  const waterTarget = Number(dashboardSummary?.today_summary?.water?.target ?? 0);
  const workoutCompleted = Number(
    dashboardSummary?.today_summary?.workout?.completed_exercises ?? 0,
  );
  const workoutTarget = Number(
    dashboardSummary?.today_summary?.workout?.planned_exercises ??
      firstWorkoutDay?.exercises?.length ??
      0,
  );
  const notifications = buildDashboardNotifications({
    streak: analytics.current_streak ?? 0,
    caloriesPercent: dashboardSummary?.today_summary?.calories?.percent ?? 0,
    proteinPercent: dashboardSummary?.today_summary?.protein?.percent ?? 0,
    waterPercent: dashboardSummary?.today_summary?.water?.percent ?? 0,
    workoutPercent: dashboardSummary?.today_summary?.workout?.percent ?? 0,
    workoutCompleted,
    workoutTarget,
    smartNotifications,
    readinessStatus: wearableSummary?.readiness_status,
  });

  const weightValues =
    checkins && checkins.length > 0
      ? [...checkins]
          .reverse()
          .slice(-7)
          .map((item: any) => Number(item.current_weight || item.current_weight_kg || 0))
          .filter((value) => value > 0)
      : [80, 79.5, 79.2, 78.8, 78.5, 78.1, 77.8];

  const weightSeries = useMemo(
    () =>
      dashboardSummary?.weight_progress?.length
        ? dashboardSummary.weight_progress.map((item: any) => ({
            label: shortDate(item.date),
            value: item.weight,
          }))
        : weightValues.map((value, index) => ({
            label: ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"][index] || "",
            value,
          })),
    [dashboardSummary, weightValues],
  );
  const combinedSeries = useMemo(
    () =>
      dashboardSummary?.combined_progress?.length
        ? dashboardSummary.combined_progress.map((item: any) => ({
            label: shortDate(item.date),
            value: item.score,
          }))
        : [],
    [dashboardSummary],
  );
  const averageWeight =
    weightValues.length > 0
      ? weightValues.reduce((sum, value) => sum + value, 0) / weightValues.length
      : Number(profile?.weight_kg ?? 0);
  const weeklyChange =
    weightValues.length > 1
      ? weightValues[weightValues.length - 1] - weightValues[0]
      : Number(analytics.weight_change_kg ?? 0);
  const bestDay = getBestDay(weightValues);
  const goalRate = getGoalRate(profile?.goal);
  const mainValue = dashboardSummary?.headline ?? "Summary";

  return (
    <main className="min-h-screen overflow-x-hidden bg-[#0a0a0a] text-[#e5e2e1]">
      <AppRail active="dashboard" onLogout={onLogout} />

      <section className="min-h-screen pb-24 md:ml-28 md:pb-12">
        <header className="flex items-start justify-between px-4 py-5 sm:px-6 lg:px-8">
          <div>
            <p className="mb-2 text-xs font-bold uppercase tracking-[0.45em] text-[#aeb59a]">
              Good Morning
            </p>

            <h1
              className="text-5xl uppercase leading-none tracking-[0.08em] text-[#caf300] md:text-6xl"
              style={{
                fontFamily: "Orbitron, sans-serif",
                fontWeight: 500,
                textShadow: "0 0 18px rgba(202, 243, 0, 0.35)",
              }}
            >
              {profile?.name || "Athlete"}
            </h1>
          </div>

          <div className="relative flex items-center gap-4">
            <button
              type="button"
              onClick={() => setNotificationsOpen((current) => !current)}
              className="relative rounded-full p-3 text-white transition hover:bg-white/10"
              aria-label="Open notifications"
            >
              <span className="material-symbols-outlined">notifications</span>
              {notifications.length > 0 && (
                <span className="absolute right-2 top-2 flex h-5 min-w-5 items-center justify-center rounded-full bg-[#caf300] px-1 text-[10px] font-black text-[#171e00]">
                  {notifications.length}
                </span>
              )}
            </button>

            {notificationsOpen && (
              <section className="absolute right-16 top-14 z-50 w-[min(360px,calc(100vw-2rem))] overflow-hidden rounded-2xl border border-white/10 bg-[#121212]/95 shadow-2xl backdrop-blur-xl">
                <div className="border-b border-white/10 px-5 py-4">
                  <h2 className="font-black text-white">Notifications</h2>
                  <p className="mt-1 text-xs text-[#c5c9ac]">
                    Signals from today&apos;s workout, nutrition, recovery, wearable
                    data, and streak.
                  </p>
                </div>
                <div className="max-h-96 overflow-y-auto p-3">
                  {notifications.map((item) => (
                    <Link
                      key={item.title}
                      href={item.href}
                      className="flex gap-3 rounded-xl border border-transparent p-3 transition hover:border-[#caf300]/20 hover:bg-[#caf300]/5"
                    >
                      <span className="material-symbols-rounded mt-0.5 text-2xl text-[#caf300]">
                        {item.icon}
                      </span>
                      <span>
                        <span className="block font-bold text-white">
                          {item.title}
                        </span>
                        <span className="mt-1 block text-sm leading-5 text-[#c5c9ac]">
                          {item.body}
                        </span>
                      </span>
                    </Link>
                  ))}
                </div>
              </section>
            )}

            <Link
              href="/profile"
              className="flex h-12 w-12 items-center justify-center rounded-full border-2 border-[#caf300] bg-[#caf300]/10 text-lg font-black text-[#caf300] transition hover:bg-[#caf300] hover:text-[#171e00]"
              title="Open profile"
            >
              {initials(profile?.name || "Fit Buddy")}
            </Link>
          </div>
        </header>

        <div className="grid grid-cols-12 gap-4 px-4 sm:px-6 lg:gap-5 lg:px-8">
          <section className="col-span-12 rounded-2xl border border-[#f97316]/25 bg-[#f97316]/10 p-5 shadow-2xl backdrop-blur-xl">
            <div className="flex flex-col gap-4 lg:flex-row lg:items-center lg:justify-between">
              <div>
                <p className="text-xs font-black uppercase tracking-[0.35em] text-[#ffad6f]">
                  Personalized dashboard mode
                </p>
                <h2 className="mt-2 text-2xl font-black text-white">
                  {dashboardMode?.mode || "General Fitness"}
                  <span className="ml-3 text-base font-bold text-[#c5c9ac]">
                    {dashboardMode?.headline || "Readiness, activity, consistency"}
                  </span>
                </h2>
                <p className="mt-2 max-w-4xl text-sm leading-6 text-[#c5c9ac]">
                  {dashboardMode?.reason ||
                    "Fit Buddy prioritizes the cards and insights that matter most for your current goal and recovery state."}
                </p>
              </div>
              <div className="flex max-w-2xl flex-wrap gap-2">
                {(dashboardMode?.priority_cards || ["Readiness", "Steps", "Sleep"]).map(
                  (item: string) => (
                    <span
                      key={item}
                      className="rounded-full border border-white/10 bg-black/25 px-3 py-2 text-xs font-black text-[#e5e2e1]"
                    >
                      {item}
                    </span>
                  ),
                )}
              </div>
            </div>
          </section>

          <MetricCard
            icon="scale"
            title="BMI"
            value={formatValue(fitness?.bmi)}
            subtitle={getBmiCategory(fitness?.bmi)}
            accent={getBmiTone(fitness?.bmi)}
            spark="M0,35 Q10,30 20,32 Q30,34 40,20 Q50,25 60,15 Q70,20 80,10 Q90,15 100,5"
          />
          <MetricCard
            icon="local_fire_department"
            title="BMR"
            value={formatValue(fitness?.bmr)}
            subtitle="kcal/day"
            accent="#f97316"
            spark="M0,25 Q15,35 30,28 Q45,20 60,32 Q75,15 90,10 L100,20"
          />
          <MetricCard
            icon="bolt"
            title="TDEE"
            value={formatValue(fitness?.tdee)}
            subtitle="kcal/day"
            accent="#caf300"
            spark="M0,30 Q20,35 40,25 Q60,15 80,20 L100,10"
          />
          <MetricCard
            icon="track_changes"
            title="Goal"
            value={goalRate.value}
            subtitle={goalRate.label}
            accent="#3b82f6"
            spark="M0,10 Q25,15 50,30 Q75,35 100,20"
          />

          <section className="col-span-12 rounded-2xl border border-white/10 bg-[#121212]/70 p-5 shadow-2xl backdrop-blur-xl lg:p-6">
            <div className="flex flex-col gap-4 lg:flex-row lg:items-start lg:justify-between">
              <div>
                <p className="text-xs font-black uppercase tracking-[0.35em] text-[#f97316]">
                  Wearable intelligence
                </p>
                <h2 className="mt-2 text-2xl font-black text-white">
                  {wearableSummary?.readiness_label
                    ? wearableSummary.readiness_label
                    : wearableSummary?.connected
                      ? `${wearableSummary.label || "Wearable"} synced`
                    : "Connect your wearable"}
                </h2>
                <p className="mt-2 max-w-3xl text-sm leading-6 text-[#c5c9ac]">
                  {adaptiveWorkout?.intensity_note ||
                    wearableSummary?.recommendation ||
                    "Connect WHOOP or Fitbit to bring sleep, recovery, steps, active minutes, calories, and detected workouts into Fit Buddy."}
                </p>
              </div>
              <Link
                href="/profile"
                className="inline-flex items-center justify-center gap-2 rounded-xl border border-[#f97316]/40 px-5 py-3 text-sm font-black text-[#ffad6f] transition hover:bg-[#f97316] hover:text-white"
              >
                <span className="material-symbols-outlined text-lg">
                  monitor_heart
                </span>
                Manage integrations
              </Link>
            </div>

            <div className="mt-5 grid gap-3 md:grid-cols-5">
              <WearableTile
                label="Readiness"
                value={
                  wearableSummary?.readiness_score
                    ? `${wearableSummary.readiness_score}/100`
                    : "Not ready"
                }
                icon="offline_bolt"
                color={readinessColor(wearableSummary?.readiness_status)}
              />
              <WearableTile
                label="Sleep"
                value={formatSleep(wearableSummary?.sleep_minutes)}
                icon="bedtime"
                color="#60a5fa"
              />
              <WearableTile
                label="Recovery"
                value={formatOptionalMetric(wearableSummary?.recovery_score, "%")}
                icon="favorite"
                color="#4edea3"
              />
              <WearableTile
                label="Activity"
                value={
                  wearableSummary?.steps
                    ? `${Math.round(Number(wearableSummary.steps)).toLocaleString()} steps`
                    : formatOptionalMetric(wearableSummary?.active_minutes, " min")
                }
                icon="directions_run"
                color="#f97316"
              />
              <WearableTile
                label="Latest workout"
                value={
                  wearableSummary?.latest_workout
                    ? `${formatOptionalMetric(
                        wearableSummary.latest_workout.duration_minutes,
                        " min",
                      )}`
                    : "Not detected"
                }
                icon="fitness_center"
                color="#caf300"
              />
            </div>

            {habitInsights.length > 0 && (
              <div className="mt-5 grid gap-3 md:grid-cols-2 xl:grid-cols-3">
                {habitInsights.slice(0, 3).map((insight: any) => (
                  <Link
                    key={`${insight.title}-${insight.href}`}
                    href={insight.href || "/dashboard"}
                    className="rounded-xl border border-white/10 bg-black/20 p-4 transition hover:border-[#f97316]/40 hover:bg-[#f97316]/5"
                  >
                    <div className="flex items-start gap-3">
                      <span className="material-symbols-rounded text-2xl text-[#f97316]">
                        {insight.icon || "tips_and_updates"}
                      </span>
                      <span>
                        <span className="block font-black text-white">
                          {insight.title}
                        </span>
                        <span className="mt-1 block text-sm leading-5 text-[#c5c9ac]">
                          {insight.body}
                        </span>
                      </span>
                    </div>
                  </Link>
                ))}
              </div>
            )}
          </section>

          <section className="col-span-12 rounded-2xl border border-white/10 bg-[#121212]/70 p-5 shadow-2xl backdrop-blur-xl lg:col-span-8 lg:p-6">
            <div className="mb-6 flex items-center justify-between gap-4">
              <h2
                className="mt-1 text-4xl tracking-[-0.03em] text-[#d8ddc0]"
                style={{
                  fontWeight: 800,
                  textShadow: "0 0 10px rgba(216, 221, 192, 0.12)",
                }}
              >
                {mainValue}
              </h2>
              <select
                value={periodDays}
                onChange={(event) => setPeriodDays(Number(event.target.value))}
                className="rounded-lg border border-[#444932] bg-[#201f1f] px-3 py-2 text-sm text-[#c5c9ac] outline-none"
              >
                <option value={7}>Last 1 week</option>
                <option value={14}>Last 2 weeks</option>
                <option value={30}>This month</option>
              </select>
            </div>

            <div className="grid gap-5 xl:grid-cols-2">
              <LineChartCard
                title="Weight progress"
                series={weightSeries}
                color="#caf300"
                suffix="kg"
              />
              <LineChartCard
                title="Workout + diet score"
                series={combinedSeries}
                color="#f97316"
                suffix="%"
                fixedMax={100}
                fixedMin={0}
              />
            </div>

            <div className="mt-10 grid gap-5 rounded-xl border border-white/10 p-5 sm:grid-cols-3">
              <ProgressStat
                icon="trending_down"
                label="Avg. weight"
                value={`${formatValue(averageWeight)} kg`}
                note={`${formatSigned(weeklyChange)} kg`}
                color="#caf300"
              />
              <ProgressStat
                icon="schedule"
                label="Weekly change"
                value={`${formatSigned(weeklyChange)} kg`}
                note={`${Math.abs((weeklyChange / Math.max(averageWeight, 1)) * 100).toFixed(1)}%`}
                color="#f97316"
              />
              <ProgressStat
                icon="stars"
                label="Best day"
                value={bestDay}
                note="Top trend"
                color="#caf300"
              />
            </div>
          </section>

          <section className="col-span-12 rounded-2xl border border-white/10 bg-[#121212]/70 p-5 shadow-2xl backdrop-blur-xl lg:col-span-4 lg:p-6">
            <h2 className="text-2xl font-bold text-white">
              Today&apos;s summary
            </h2>
            <div className="mt-7 space-y-7">
              <SummaryBar
                icon="local_fire_department"
                label="Calories"
                value={`${Math.round(caloriesNow)} / ${Math.round(caloriesTarget || 0)} kcal`}
                percent={
                  dashboardSummary?.today_summary?.calories?.percent ?? 0
                }
                color="#caf300"
              />
              <SummaryBar
                icon="fitness_center"
                label="Workouts"
                value={`${workoutCompleted} / ${workoutTarget} exercises`}
                percent={dashboardSummary?.today_summary?.workout?.percent ?? 0}
                color="#f97316"
              />
              <SummaryBar
                icon="restaurant_menu"
                label="Protein"
                value={`${proteinNow} / ${Math.round(proteinTarget || 0)} g`}
                percent={dashboardSummary?.today_summary?.protein?.percent ?? 0}
                color="#4edea3"
              />
              <SummaryBar
                icon="water_drop"
                label="Water"
                value={`${waterNow} / ${waterTarget} L`}
                percent={dashboardSummary?.today_summary?.water?.percent ?? 0}
                color="#3b82f6"
              />
            </div>
            <p className="mt-6 rounded-xl border border-white/10 bg-black/20 p-4 text-xs leading-5 text-[#c5c9ac]">
              {adaptiveDiet?.applied
                ? `Smart target: ${adaptiveDiet.base_calories} kcal base ${
                    adaptiveDiet.wearable_adjustment >= 0 ? "+" : ""
                  }${adaptiveDiet.wearable_adjustment} wearable adjustment = ${adaptiveDiet.final_calories} kcal. ${adaptiveDiet.reason}`
                : "Calories, protein, carbs, fats, and water come from today's nutrition logs. Workout progress comes from completed exercises in today's completed workout sessions."}
            </p>

            <Link
              href="/checkin"
              className="mt-8 flex w-full items-center justify-between rounded-xl bg-[#caf300] px-6 py-4 font-black text-black shadow-[0_0_20px_rgba(202,243,0,0.25)] transition hover:scale-[1.02]"
            >
              <span className="flex items-center gap-3">
                <span className="material-symbols-outlined">check_circle</span>
                Check-in
              </span>
              <span className="material-symbols-outlined">chevron_right</span>
            </Link>
          </section>

          <section className="col-span-12 rounded-2xl border border-[#caf300]/20 bg-[#caf300]/10 p-5 shadow-2xl backdrop-blur-xl lg:p-6">
            <div className="flex flex-col gap-4 md:flex-row md:items-center md:justify-between">
              <div>
                <h2 className="text-2xl font-bold text-[#caf300]">
                  Trainer recommendations
                </h2>
                <p className="mt-1 text-sm text-[#c5c9ac]">
                  Quick guidance from your latest report.
                </p>
              </div>
            </div>

            <div className="mt-5 grid gap-3 md:grid-cols-2">
              {(trainerReport.adaptive_recommendations || [])
                .slice(0, 4)
                .map((item: string, index: number) => (
                  <div
                    key={`${item}-${index}`}
                    className="rounded-xl border border-white/10 bg-black/30 p-4 text-sm text-[#e5e2e1]"
                  >
                    <span className="mr-2 text-[#caf300]">✓</span>
                    {item}
                  </div>
                ))}
            </div>
          </section>
        </div>
      </section>
    </main>
  );
}

function MetricCard({
  icon,
  title,
  value,
  subtitle,
  accent,
  spark,
}: {
  icon: string;
  title: string;
  value: string;
  subtitle: string;
  accent: string;
  spark: string;
}) {
  return (
    <section className="col-span-12 flex min-h-36 flex-col justify-between rounded-xl border border-white/10 bg-[#121212]/70 p-4 shadow-2xl backdrop-blur-xl sm:col-span-6 xl:col-span-3">
      <div className="flex items-start gap-3">
        <div
          className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full"
          style={{ backgroundColor: `${accent}20`, color: accent }}
        >
          <span className="material-symbols-outlined text-[22px]">{icon}</span>
        </div>
        <div className="min-w-0">
          <p className="text-xs font-black uppercase tracking-wide text-[#c5c9ac]">{title}</p>
          <h2 className="mt-2 text-4xl font-black leading-none tracking-tight text-white lg:text-[2.75rem]">
            {value}
          </h2>
          <p className="mt-2 min-h-8 max-w-48 text-xs font-black leading-4" style={{ color: accent }}>
            {subtitle}
          </p>
        </div>
      </div>
      <svg className="mt-3 h-8 w-full opacity-70" viewBox="0 0 100 40">
        <path
          d={spark}
          fill="none"
          stroke={accent}
          strokeLinecap="round"
          strokeLinejoin="round"
          strokeWidth="2"
        />
        <circle cx="100" cy={spark.endsWith("5") ? "5" : spark.endsWith("10") ? "10" : "20"} r="3" fill={accent} />
      </svg>
    </section>
  );
}

function LineChartCard({
  title,
  series,
  color,
  suffix,
  fixedMin,
  fixedMax,
}: {
  title: string;
  series: Array<{ label: string; value: number | null | undefined }>;
  color: string;
  suffix: string;
  fixedMin?: number;
  fixedMax?: number;
}) {
  const cleanSeries = series.filter(
    (item) => item.value !== null && item.value !== undefined && !Number.isNaN(Number(item.value)),
  );
  const points = buildSeriesChartPoints(cleanSeries, 700, 190, fixedMin, fixedMax);
  const fill = `0,190 ${points} 700,190`;
  const latest = cleanSeries[cleanSeries.length - 1]?.value;
  const labelStep = Math.max(1, Math.ceil(series.length / 5));
  const gradientId = `chartFill-${title.replace(/[^a-zA-Z0-9]/g, "-")}`;

  return (
    <div className="rounded-xl border border-white/10 bg-black/20 p-4">
      <div className="mb-3 flex items-center justify-between">
        <h3 className="font-bold text-white">{title}</h3>
        <span className="text-sm font-bold" style={{ color }}>
          {latest === null || latest === undefined ? "No data" : `${formatValue(latest)}${suffix}`}
        </span>
      </div>
      <div className="relative h-56">
        <div className="absolute inset-0 flex flex-col justify-between opacity-10">
          {[0, 1, 2, 3].map((item) => (
            <div key={item} className="border-t border-white" />
          ))}
        </div>
        <svg viewBox="0 0 700 210" className="relative h-full w-full overflow-visible">
          <defs>
            <linearGradient id={gradientId} x1="0" x2="0" y1="0" y2="1">
              <stop offset="0%" stopColor={color} stopOpacity="0.25" />
              <stop offset="100%" stopColor={color} stopOpacity="0" />
            </linearGradient>
          </defs>
          <polygon points={fill} fill={`url(#${gradientId})`} />
          <polyline
            points={points}
            fill="none"
            stroke={color}
            strokeLinecap="round"
            strokeLinejoin="round"
            strokeWidth="4"
          />
          {points.split(" ").filter(Boolean).map((point, index) => {
            const [x, y] = point.split(",");
            return (
              <circle
                key={`${point}-${index}`}
                cx={x}
                cy={y}
                r="4"
                fill={color}
                stroke="#121212"
                strokeWidth="2"
              />
            );
          })}
        </svg>
      </div>
      <div className="mt-2 flex justify-between text-[10px] font-semibold text-[#8f9378]">
        {series.map((item, index) => (
          <span
            key={`${item.label}-${index}`}
            className={index % labelStep === 0 || index === series.length - 1 ? "" : "opacity-0"}
          >
            {item.label}
          </span>
        ))}
      </div>
    </div>
  );
}

function SummaryBar({
  icon,
  label,
  value,
  percent,
  color,
}: {
  icon: string;
  label: string;
  value: string;
  percent: number;
  color: string;
}) {
  const safePercent = clampPercent(percent);

  return (
    <div className="space-y-2">
      <div className="flex items-center justify-between gap-4">
        <div className="flex items-center gap-4">
          <div
            className="flex h-12 w-12 shrink-0 items-center justify-center rounded-full"
            style={{ backgroundColor: `${color}20`, color }}
          >
            <span className="material-symbols-outlined">{icon}</span>
          </div>
          <div>
            <p className="text-sm text-[#c5c9ac]">{label}</p>
            <p className="font-bold text-white">{value}</p>
          </div>
        </div>
        <span className="text-sm font-bold" style={{ color }}>
          {safePercent}%
        </span>
      </div>
      <div className="h-2 overflow-hidden rounded-full bg-[#353534]">
        <div
          className="h-full rounded-full"
          style={{ width: `${safePercent}%`, backgroundColor: color }}
        />
      </div>
    </div>
  );
}

function WearableTile({
  label,
  value,
  icon,
  color,
}: {
  label: string;
  value: string;
  icon: string;
  color: string;
}) {
  return (
    <div className="rounded-xl border border-white/10 bg-black/20 p-4">
      <div className="flex items-center gap-3">
        <div
          className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full"
          style={{ backgroundColor: `${color}20`, color }}
        >
          <span className="material-symbols-outlined text-[22px]">{icon}</span>
        </div>
        <div className="min-w-0">
          <p className="text-xs font-black uppercase tracking-wide text-[#c5c9ac]">
            {label}
          </p>
          <p className="mt-1 truncate text-lg font-black text-white">{value}</p>
        </div>
      </div>
    </div>
  );
}

function ProgressStat({
  icon,
  label,
  value,
  note,
  color,
}: {
  icon: string;
  label: string;
  value: string;
  note: string;
  color: string;
}) {
  return (
    <div className="min-w-0">
      <div className="flex items-center gap-2 text-[#c5c9ac]">
        <span className="material-symbols-outlined text-xl" style={{ color }}>
          {icon}
        </span>
        <span className="text-sm font-semibold">{label}</span>
      </div>
      <p className="mt-2 truncate text-2xl font-bold text-white">{value}</p>
      <p className="mt-1 text-sm font-semibold text-[#caf300]">{note}</p>
    </div>
  );
}

function firstName(name: string) {
  return name.trim().split(" ")[0] || "Athlete";
}

function initials(name: string) {
  return (
    name
      .trim()
      .split(/\s+/)
      .slice(0, 2)
      .map((part) => part[0]?.toUpperCase())
      .join("") || "U"
  );
}

function formatValue(value: any) {
  if (value === null || value === undefined || Number.isNaN(Number(value))) {
    return "0";
  }

  const number = Number(value);
  return number > 100 ? String(Math.round(number)) : number.toFixed(1);
}

function formatSigned(value: any) {
  if (value === null || value === undefined || Number.isNaN(Number(value))) {
    return "0.0";
  }

  const number = Number(value);
  return `${number > 0 ? "+" : ""}${number.toFixed(1)}`;
}

function formatOptionalMetric(value: any, suffix = "") {
  if (value === null || value === undefined || Number.isNaN(Number(value))) {
    return "Not synced";
  }

  const number = Number(value);
  const formatted = number > 100 ? Math.round(number).toLocaleString() : formatValue(number);
  return `${formatted}${suffix}`;
}

function formatSleep(value: any) {
  if (value === null || value === undefined || Number.isNaN(Number(value))) {
    return "Not synced";
  }

  const totalMinutes = Number(value);
  const hours = Math.floor(totalMinutes / 60);
  const minutes = Math.round(totalMinutes % 60);
  return `${hours}h ${minutes}m`;
}

function readinessColor(status: any) {
  if (status === "green") {
    return "#4edea3";
  }

  if (status === "yellow") {
    return "#facc15";
  }

  if (status === "red") {
    return "#fb7185";
  }

  return "#f97316";
}

function getBmiCategory(value: any) {
  const bmi = Number(value);

  if (!Number.isFinite(bmi) || bmi <= 0) {
    return "BMI unavailable";
  }

  if (bmi < 18.5) {
    return "Underweight";
  }

  if (bmi <= 24.9) {
    return "Healthy Weight / Optimal Range";
  }

  if (bmi <= 29.9) {
    return "Overweight";
  }

  if (bmi <= 34.9) {
    return "Class 1 Obesity";
  }

  if (bmi <= 39.9) {
    return "Class 2 Obesity";
  }

  return "Class 3 Obesity (Severe)";
}

function getBmiTone(value: any) {
  const bmi = Number(value);

  if (!Number.isFinite(bmi) || bmi <= 0) {
    return "#8f9378";
  }

  if (bmi < 18.5) {
    return "#facc15";
  }

  if (bmi <= 24.9) {
    return "#4edea3";
  }

  if (bmi <= 29.9) {
    return "#f97316";
  }

  return "#fb7185";
}

function clampPercent(value: any) {
  if (value === null || value === undefined || Number.isNaN(Number(value))) {
    return 0;
  }

  return Math.max(0, Math.min(100, Math.round(Number(value))));
}

function buildChartPoints(values: number[], width: number, height: number) {
  const cleanValues = values.filter((item) => !Number.isNaN(item));

  if (cleanValues.length === 0) {
    return `0,${height * 0.8} ${width},${height * 0.2}`;
  }

  const min = Math.min(...cleanValues);
  const max = Math.max(...cleanValues);
  const range = max - min || 1;

  return cleanValues
    .map((value, index) => {
      const x =
        cleanValues.length === 1
          ? width / 2
          : (index / (cleanValues.length - 1)) * width;
      const y = height - 20 - ((value - min) / range) * (height - 60);
      return `${x},${y}`;
    })
    .join(" ");
}

function buildSeriesChartPoints(
  series: Array<{ value: number | null | undefined }>,
  width: number,
  height: number,
  fixedMin?: number,
  fixedMax?: number,
) {
  const values = series
    .map((item) => Number(item.value))
    .filter((value) => !Number.isNaN(value));

  if (values.length === 0) {
    return `0,${height * 0.8} ${width},${height * 0.8}`;
  }

  const min = fixedMin ?? Math.min(...values);
  const max = fixedMax ?? Math.max(...values);
  const range = max - min || 1;

  return values
    .map((value, index) => {
      const x = values.length === 1 ? width / 2 : (index / (values.length - 1)) * width;
      const y = height - 20 - ((value - min) / range) * (height - 60);
      return `${x},${y}`;
    })
    .join(" ");
}

function shortDate(value: string) {
  const date = new Date(`${value}T00:00:00`);

  if (Number.isNaN(date.getTime())) {
    return value;
  }

  return `${date.getMonth() + 1}/${date.getDate()}`;
}

function getBestDay(values: number[]) {
  if (values.length === 0) {
    return "Sunday";
  }

  const days = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];
  const target =
    values[values.length - 1] <= values[0]
      ? Math.min(...values)
      : Math.max(...values);
  const index = values.findIndex((value) => value === target);
  return days[Math.max(0, index % days.length)] || "Sunday";
}

function getGoalRate(goal: string | undefined) {
  const normalizedGoal = String(goal || "").toLowerCase();

  if (
    normalizedGoal.includes("muscle") ||
    normalizedGoal.includes("bodybuilding") ||
    normalizedGoal === "gain_muscle"
  ) {
    return { value: "+0.3", label: "kg/wk Muscle gain pace" };
  }

  if (normalizedGoal.includes("strength")) {
    return { value: "0.0", label: "kg/wk Strength focus" };
  }

  if (normalizedGoal.includes("endurance")) {
    return { value: "0.0", label: "kg/wk Endurance focus" };
  }

  return { value: "-0.5", label: "kg/wk Lose weight pace" };
}

function buildDashboardNotifications({
  streak,
  caloriesPercent,
  proteinPercent,
  waterPercent,
  workoutPercent,
  workoutCompleted,
  workoutTarget,
  smartNotifications,
  readinessStatus,
}: {
  streak: number;
  caloriesPercent: number;
  proteinPercent: number;
  waterPercent: number;
  workoutPercent: number;
  workoutCompleted: number;
  workoutTarget: number;
  smartNotifications?: Array<{
    icon?: string;
    title: string;
    body: string;
    href?: string;
    priority?: string;
  }>;
  readinessStatus?: string;
}) {
  const items: Array<{
    icon: string;
    title: string;
    body: string;
    href: string;
  }> = [];

  for (const item of smartNotifications || []) {
    items.push({
      icon: item.icon || "tips_and_updates",
      title: item.title,
      body: item.body,
      href: item.href || "/dashboard",
    });
  }

  if (readinessStatus === "red") {
    items.push({
      icon: "self_improvement",
      title: "Recovery day",
      body: "Your readiness is red. Use the recovery workout and avoid hard sets today.",
      href: "/workouts",
    });
  } else if (readinessStatus === "yellow") {
    items.push({
      icon: "offline_bolt",
      title: "Reduce intensity",
      body: "Your readiness is yellow. Reduce sets or load and avoid max-effort work.",
      href: "/workouts",
    });
  }

  if (workoutTarget > 0 && workoutPercent < 100) {
    items.push({
      icon: "fitness_center",
      title: "Workout in progress",
      body: `${workoutCompleted} of ${workoutTarget} exercises are checked today.`,
      href: "/workouts",
    });
  }

  if (proteinPercent < 80) {
    items.push({
      icon: "restaurant",
      title: "Protein is behind target",
      body: "Log your next planned meal or add an estimate to update the macro meter.",
      href: "/diet",
    });
  }

  if (waterPercent < 75) {
    items.push({
      icon: "water_drop",
      title: "Hydration needs attention",
      body: "Water intake is below target for today.",
      href: "/diet",
    });
  }

  if (caloriesPercent > 110) {
    items.push({
      icon: "local_fire_department",
      title: "Calories are above plan",
      body: "Review today's logged meals and adjust the next meal if needed.",
      href: "/diet",
    });
  }

  if (streak > 0) {
    items.push({
      icon: "timer",
      title: `${streak} day streak`,
      body: "Submit today's check-in and keep workout and diet adherence above target.",
      href: "/checkin",
    });
  } else {
    items.push({
      icon: "assignment",
      title: "Start your streak",
      body: "Submit a check-in after logging today's workout and meals.",
      href: "/checkin",
    });
  }

  return items.slice(0, 5);
}


