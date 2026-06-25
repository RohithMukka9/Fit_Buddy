"use client";

import { API_BASE_URL, apiUrl } from "@/lib/api";
import { useRouter } from "next/navigation";
import { useEffect, useState, type FormEvent } from "react";
import AppRail from "@/components/AppRail";

type UserData = {
  id: number;
  name: string;
};

type ProfileData = {
  weight_kg: number;
};

type TrainerReport = {
  profile: ProfileData;
  progress_analytics?: {
    weight_change_kg?: number;
  };
};

type Checkin = {
  id?: number;
  checkin_date?: string;
  current_weight?: number;
  current_weight_kg?: number;
  sleep_hours?: number;
  energy_level?: string;
  workout_adherence?: number;
  diet_adherence?: number;
  notes?: string;
};

export default function CheckInPage() {
  const router = useRouter();
  const [profileId, setProfileId] = useState<number | null>(null);
  const [userName, setUserName] = useState("Athlete");
  const [startWeight, setStartWeight] = useState(0);
  const [checkins, setCheckins] = useState<Checkin[]>([]);
  const [form, setForm] = useState({
    checkin_date: new Date().toISOString().slice(0, 10),
    current_weight: "74.2",
    sleep_hours: "7.5",
    energy_level: "7",
    workout_adherence: "100",
    diet_adherence: "100",
    notes: "",
  });
  const [message, setMessage] = useState("");
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    async function loadCheckinContext() {
      const token = localStorage.getItem("token");

      if (!token) {
        router.push("/signin");
        return;
      }

      try {
        const meResponse = await fetch(
          `${API_BASE_URL}/me?token=${token}`,
        );

        if (!meResponse.ok) {
          localStorage.removeItem("token");
          localStorage.removeItem("profile_id");
          router.push("/signin");
          return;
        }

        const meData = (await meResponse.json()) as UserData;
        setProfileId(meData.id);
        setUserName(meData.name);
        localStorage.setItem("profile_id", String(meData.id));

        const [reportResponse, checkinsResponse] = await Promise.all([
          fetch(`${API_BASE_URL}/trainer-report/${meData.id}`),
          fetch(`${API_BASE_URL}/checkins/${meData.id}`),
        ]);

        if (reportResponse.ok) {
          const report = (await reportResponse.json()) as TrainerReport;
          const profileWeight = report.profile.weight_kg;
          setStartWeight(profileWeight);
          setForm((current) => ({
            ...current,
            current_weight: String(profileWeight),
          }));
        }

        if (checkinsResponse.ok) {
          const checkinData = (await checkinsResponse.json()) as Checkin[];
          setCheckins(checkinData);

          if (checkinData[0]) {
            const latestWeight =
              checkinData[0].current_weight ?? checkinData[0].current_weight_kg;
            setForm((current) => ({
              ...current,
              current_weight: latestWeight
                ? String(latestWeight)
                : current.current_weight,
              sleep_hours: checkinData[0].sleep_hours
                ? String(checkinData[0].sleep_hours)
                : current.sleep_hours,
              energy_level: parseEnergy(checkinData[0].energy_level),
              workout_adherence: String(checkinData[0].workout_adherence ?? 100),
              diet_adherence: String(checkinData[0].diet_adherence ?? 100),
            }));
          }
        }
      } catch (error) {
        console.error("Error loading check-in context:", error);
      } finally {
        setLoading(false);
      }
    }

    loadCheckinContext();
  }, [router]);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();

    const storedProfileId = profileId ?? Number(localStorage.getItem("profile_id"));

    if (!storedProfileId) {
      router.push("/signin");
      return;
    }

    setSubmitting(true);
    setMessage("");

    const payload = {
      profile_id: storedProfileId,
      checkin_date: form.checkin_date,
      current_weight: Number(form.current_weight),
      sleep_hours: Number(form.sleep_hours),
      energy_level: form.energy_level,
      workout_adherence: Number(form.workout_adherence),
      diet_adherence: Number(form.diet_adherence),
      notes: form.notes,
    };

    try {
      const response = await fetch(apiUrl("/checkins"), {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify(payload),
      });

      if (!response.ok) {
        throw new Error("Check-in failed");
      }

      const savedCheckin = (await response.json()) as Checkin;
      setCheckins((current) => [savedCheckin, ...current]);
      setForm((current) => ({
        ...current,
        notes: "",
      }));
      setMessage("Check-in submitted successfully.");
    } catch (error) {
      console.error("Check-in error:", error);
      setMessage("Something went wrong. Please try again.");
    } finally {
      setSubmitting(false);
    }
  }

  function updateForm(name: keyof typeof form, value: string) {
    setForm((current) => ({
      ...current,
      [name]: value,
    }));
  }

  const currentWeight = Number(form.current_weight || 0);
  const trendData = buildTrendData(
    checkins,
    currentWeight || startWeight,
    form.checkin_date,
  );
  const trendWeights = trendData.map((item) => item.weight);
  const weightChange = currentWeight && startWeight ? currentWeight - startWeight : 0;

  if (loading) {
    return (
      <main className="flex min-h-screen items-center justify-center bg-[#070809] text-white">
        <div className="rounded-2xl border border-white/10 bg-[#121212]/80 p-8">
          Loading check-in...
        </div>
      </main>
    );
  }

  return (
    <main className="min-h-screen bg-[#070809] text-[#e5e2e1]">
      <AppRail active="checkin" />

      <section className="min-h-screen px-4 py-8 pb-24 md:ml-28 md:px-8">
        <header className="mb-8">
          <h1 className="text-4xl font-black tracking-tight text-white">
            Daily Check-in
          </h1>
          <p className="mt-2 text-lg text-[#b8b8c0]">
            Track your progress. Share honest updates. Get better results.
          </p>
        </header>

        <div className="grid gap-5 xl:grid-cols-[minmax(0,1fr)_360px]">
          <form
            onSubmit={handleSubmit}
            className="rounded-2xl border border-white/10 bg-[#121212]/80 p-4 shadow-2xl backdrop-blur-xl md:p-5"
          >
            <h2 className="mb-5 text-center text-2xl font-black text-white">
              How are you feeling today?
            </h2>

            <div className="space-y-3">
              <CheckinRow icon="calendar_today" label="Date" hint="Check-in date">
                <input
                  type="date"
                  value={form.checkin_date}
                  onChange={(event) => updateForm("checkin_date", event.target.value)}
                  className="flex-1 rounded-xl border border-white/15 bg-[#111418] px-4 py-3 text-white outline-none focus:border-[#caf300]/60"
                />
              </CheckinRow>

              <CheckinRow icon="scale" label="Weight" hint="kg">
                <div className="flex flex-1 items-center justify-between gap-4">
                  <button
                    type="button"
                    onClick={() =>
                      updateForm(
                        "current_weight",
                        String(Math.max(1, currentWeight - 0.1).toFixed(1)),
                      )
                    }
                    className="flex h-10 w-10 items-center justify-center rounded-xl border border-white/10 bg-white/5 text-xl"
                  >
                    -
                  </button>
                  <div className="min-w-[130px] text-center text-4xl font-black text-white sm:text-5xl">
                    {formatNumber(currentWeight)}
                    <span className="ml-2 text-xl font-medium text-[#a8a8b2]">
                      kg
                    </span>
                  </div>
                  <button
                    type="button"
                    onClick={() =>
                      updateForm(
                        "current_weight",
                        String((currentWeight + 0.1).toFixed(1)),
                      )
                    }
                    className="flex h-10 w-10 items-center justify-center rounded-xl border border-white/10 bg-white/5 text-xl"
                  >
                    +
                  </button>
                  <div className="hidden text-right md:block">
                    <p className="text-xl font-black text-[#caf300]">
                      {formatSigned(weightChange)} kg
                    </p>
                    <p className="text-sm text-[#c5c9ac]">vs start</p>
                  </div>
                </div>
              </CheckinRow>

              <CheckinRow icon="bolt" label="Energy level" hint="1 - 10">
                <RangeField
                  value={form.energy_level}
                  min="1"
                  max="10"
                  step="1"
                  unit=""
                  onChange={(value) => updateForm("energy_level", value)}
                />
              </CheckinRow>

              <CheckinRow icon="dark_mode" label="Sleep hours" hint="hours">
                <RangeField
                  value={form.sleep_hours}
                  min="0"
                  max="12"
                  step="0.5"
                  unit="h"
                  onChange={(value) => updateForm("sleep_hours", value)}
                />
              </CheckinRow>

              <CheckinRow icon="target" label="Adherence" hint="How did you do?">
                <div className="grid flex-1 gap-4 md:grid-cols-2">
                  <ToggleField
                    label="Followed workout"
                    checked={Number(form.workout_adherence) >= 70}
                    onChange={(checked) =>
                      updateForm("workout_adherence", checked ? "100" : "40")
                    }
                  />
                  <ToggleField
                    label="Followed diet"
                    checked={Number(form.diet_adherence) >= 70}
                    onChange={(checked) =>
                      updateForm("diet_adherence", checked ? "100" : "40")
                    }
                  />
                </div>
              </CheckinRow>

              <CheckinRow icon="edit_square" label="Notes" hint="Anything to add?">
                <textarea
                  value={form.notes}
                  onChange={(event) => updateForm("notes", event.target.value)}
                  placeholder="Any notes for your coach?"
                  className="min-h-24 flex-1 rounded-xl border border-white/15 bg-[#111418] px-4 py-3 text-white outline-none placeholder:text-[#8f9378] focus:border-[#caf300]/60"
                />
              </CheckinRow>
            </div>

            <button
              type="submit"
              disabled={submitting}
              className="mt-5 flex w-full items-center justify-center gap-3 rounded-2xl bg-[#caf300] py-4 text-xl font-black text-[#171e00] transition hover:bg-[#d8ff2a] disabled:cursor-not-allowed disabled:opacity-60"
            >
              <span className="material-symbols-outlined">check_circle</span>
              {submitting ? "Submitting..." : "Submit check-in"}
            </button>

            {message && (
              <p className="mt-4 rounded-xl border border-[#caf300]/30 bg-[#caf300]/10 p-4 text-[#caf300]">
                {message}
              </p>
            )}
          </form>

          <aside className="space-y-5 rounded-2xl border border-white/10 bg-[#121212]/80 p-5 shadow-2xl backdrop-blur-xl">
            <div className="flex items-center justify-between">
              <h2 className="text-xl font-black text-white">Weight trend</h2>
              <span className="rounded-lg border border-white/10 bg-white/5 px-3 py-2 text-sm text-[#c5c9ac]">
                Live
              </span>
            </div>

            <div className="flex items-end justify-between">
              <div>
                <p className="text-3xl font-black text-white">
                  {formatNumber(currentWeight)}{" "}
                  <span className="text-lg font-medium">kg</span>
                </p>
                <p className="text-sm text-[#c5c9ac]">Today</p>
              </div>
              <div className="text-right">
                <p className="text-xl font-black text-[#caf300]">
                  {formatSigned(weightChange)} kg
                </p>
                <p className="text-sm text-[#c5c9ac]">vs start</p>
              </div>
            </div>

            <WeightTrend data={trendData} />

            <div className="grid grid-cols-3 divide-x divide-white/10 rounded-xl border border-white/10 bg-black/20 p-5 text-center">
              <TrendStat label="Start" value={`${formatNumber(startWeight || currentWeight)} kg`} />
              <TrendStat label="Lowest" value={`${formatNumber(Math.min(...trendWeights))} kg`} />
              <TrendStat label="Change" value={`${formatSigned(weightChange)} kg`} accent />
            </div>

            <div className="rounded-xl border border-white/10 bg-black/20 p-5">
              <div className="flex items-center gap-4">
                <span className="material-symbols-outlined text-4xl text-orange-500">
                  local_fire_department
                </span>
                <div>
                  <p className="font-black text-orange-400">Keep it up!</p>
                  <p className="mt-1 text-sm text-[#c5c9ac]">
                    {userName}, consistency is the signal your plan needs.
                  </p>
                </div>
              </div>
            </div>
          </aside>
        </div>

        <CheckinHistory checkins={checkins} userName={userName} />
      </section>
    </main>
  );
}

function CheckinRow({
  icon,
  label,
  hint,
  children,
}: {
  icon: string;
  label: string;
  hint: string;
  children: React.ReactNode;
}) {
  return (
    <section className="grid gap-4 rounded-xl border border-white/10 bg-[#171a20] p-4 md:grid-cols-[170px_1fr] md:items-center">
      <div className="flex items-center gap-3">
        <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-white/5">
          <span className="material-symbols-outlined text-2xl text-white">
            {icon}
          </span>
        </div>
        <div>
          <p className="font-bold text-white">{label}</p>
          <p className="text-sm text-[#c5c9ac]">{hint}</p>
        </div>
      </div>
      {children}
    </section>
  );
}

function RangeField({
  value,
  min,
  max,
  step,
  unit,
  onChange,
}: {
  value: string;
  min: string;
  max: string;
  step: string;
  unit: string;
  onChange: (value: string) => void;
}) {
  return (
    <div className="flex flex-1 items-center gap-3">
      <span className="w-8 text-sm text-[#c5c9ac]">{min}</span>
      <input
        type="range"
        min={min}
        max={max}
        step={step}
        value={value}
        onChange={(event) => onChange(event.target.value)}
        className="h-2 flex-1 accent-[#caf300]"
      />
      <span className="w-14 text-right text-xl font-black text-[#caf300]">
        {value}
        {unit}
      </span>
    </div>
  );
}

function ToggleField({
  label,
  checked,
  onChange,
}: {
  label: string;
  checked: boolean;
  onChange: (checked: boolean) => void;
}) {
  return (
    <button
      type="button"
      onClick={() => onChange(!checked)}
      className="flex items-center justify-between rounded-xl bg-black/20 px-4 py-3"
    >
      <span className="font-semibold text-white">{label}</span>
      <span
        className={`flex h-8 w-14 items-center rounded-full p-1 transition ${
          checked ? "bg-[#caf300]" : "bg-white/20"
        }`}
      >
        <span
          className={`h-6 w-6 rounded-full bg-white transition ${
            checked ? "translate-x-6" : "translate-x-0"
          }`}
        />
      </span>
    </button>
  );
}

type TrendPoint = {
  date: string;
  weight: number;
};

function WeightTrend({ data }: { data: TrendPoint[] }) {
  const points = buildChartPoints(data);
  const labelStep = Math.max(1, Math.ceil(data.length / 4));

  return (
    <div className="relative h-56 rounded-xl">
      <div className="absolute inset-0 flex flex-col justify-between opacity-20">
        {[0, 1, 2, 3, 4].map((item) => (
          <div key={item} className="border-t border-dashed border-white" />
        ))}
      </div>
      <svg viewBox="0 0 420 250" className="relative h-full w-full overflow-visible">
        <defs>
          <linearGradient id="weightFill" x1="0" x2="0" y1="0" y2="1">
            <stop offset="0%" stopColor="#caf300" stopOpacity="0.45" />
            <stop offset="100%" stopColor="#caf300" stopOpacity="0" />
          </linearGradient>
        </defs>
        <polygon points={`0,240 ${points} 420,240`} fill="url(#weightFill)" />
        <polyline
          points={points}
          fill="none"
          stroke="#caf300"
          strokeLinecap="round"
          strokeLinejoin="round"
          strokeWidth="4"
        />
        {points.split(" ").map((point, index) => {
          const [x, y] = point.split(",");
          return (
            <circle
              key={`${point}-${index}`}
              cx={x}
              cy={y}
              r="5"
              fill="#caf300"
              stroke="#111418"
              strokeWidth="2"
            />
          );
        })}
      </svg>
      <div className="mt-2 flex justify-between text-[11px] font-semibold text-[#8f9378]">
        {data.map((item, index) => (
          <span
            key={`${item.date}-${index}`}
            className={
              index % labelStep === 0 || index === data.length - 1
                ? ""
                : "opacity-0"
            }
          >
            {formatShortDate(item.date)}
          </span>
        ))}
      </div>
    </div>
  );
}

function TrendStat({
  label,
  value,
  accent = false,
}: {
  label: string;
  value: string;
  accent?: boolean;
}) {
  return (
    <div>
      <p className="text-sm text-[#c5c9ac]">{label}</p>
      <p className={`mt-2 font-black ${accent ? "text-[#caf300]" : "text-white"}`}>
        {value}
      </p>
    </div>
  );
}

function CheckinHistory({
  checkins,
  userName,
}: {
  checkins: Checkin[];
  userName: string;
}) {
  const sortedCheckins = [...checkins].sort((a, b) => {
    const dateA = new Date(`${a.checkin_date || ""}T00:00:00`).getTime() || 0;
    const dateB = new Date(`${b.checkin_date || ""}T00:00:00`).getTime() || 0;
    return dateB - dateA;
  });

  return (
    <section className="mt-6 rounded-2xl border border-white/10 bg-[#121212]/80 p-5 shadow-2xl backdrop-blur-xl md:p-6">
      <div className="flex flex-col gap-2 border-b border-white/10 pb-5 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <p className="text-xs font-black uppercase tracking-[0.28em] text-[#8f9378]">
            Progress log
          </p>
          <h2 className="mt-2 text-2xl font-black text-white">
            Check-in history
          </h2>
        </div>
        <p className="text-sm font-semibold text-[#c5c9ac]">
          {sortedCheckins.length} {sortedCheckins.length === 1 ? "entry" : "entries"} for {userName}
        </p>
      </div>

      {sortedCheckins.length === 0 ? (
        <div className="mt-5 rounded-xl border border-dashed border-white/15 bg-black/20 p-6 text-center">
          <span className="material-symbols-outlined text-4xl text-[#caf300]">
            assignment
          </span>
          <p className="mt-3 font-black text-white">No check-ins yet</p>
          <p className="mt-1 text-sm text-[#c5c9ac]">
            Submit your first check-in and it will appear here with date, weight, sleep, energy, and adherence.
          </p>
        </div>
      ) : (
        <div className="mt-5 grid gap-4 lg:grid-cols-2">
          {sortedCheckins.map((checkin, index) => (
            <article
              key={`${checkin.id || checkin.checkin_date || "checkin"}-${index}`}
              className="rounded-xl border border-white/10 bg-[#171a20] p-4 transition hover:border-[#f97316]/40"
            >
              <div className="flex items-start justify-between gap-4">
                <div>
                  <p className="text-sm font-black text-[#caf300]">
                    {formatLongDate(checkin.checkin_date)}
                  </p>
                  <h3 className="mt-1 text-lg font-black text-white">
                    {userName}
                  </h3>
                </div>
                <span className="rounded-full bg-[#caf300]/10 px-3 py-1 text-sm font-black text-[#caf300]">
                  {formatNumber(Number(checkin.current_weight ?? checkin.current_weight_kg ?? 0))} kg
                </span>
              </div>

              <div className="mt-4 grid grid-cols-2 gap-3 sm:grid-cols-4">
                <HistoryMetric
                  icon="scale"
                  label="Weight"
                  value={`${formatNumber(Number(checkin.current_weight ?? checkin.current_weight_kg ?? 0))} kg`}
                />
                <HistoryMetric
                  icon="dark_mode"
                  label="Sleep"
                  value={`${formatNumber(Number(checkin.sleep_hours ?? 0))} h`}
                />
                <HistoryMetric
                  icon="bolt"
                  label="Energy"
                  value={`${checkin.energy_level ?? "0"}/10`}
                />
                <HistoryMetric
                  icon="target"
                  label="Adherence"
                  value={`${Math.round(((Number(checkin.workout_adherence ?? 0) + Number(checkin.diet_adherence ?? 0)) / 2) || 0)}%`}
                />
              </div>

              <div className="mt-4 grid gap-3 sm:grid-cols-2">
                <div className="rounded-lg bg-black/20 px-3 py-2">
                  <p className="text-xs font-bold text-[#8f9378]">Workout</p>
                  <p className="mt-1 font-black text-white">
                    {Number(checkin.workout_adherence ?? 0)}%
                  </p>
                </div>
                <div className="rounded-lg bg-black/20 px-3 py-2">
                  <p className="text-xs font-bold text-[#8f9378]">Diet</p>
                  <p className="mt-1 font-black text-white">
                    {Number(checkin.diet_adherence ?? 0)}%
                  </p>
                </div>
              </div>

              {checkin.notes && (
                <p className="mt-4 rounded-lg border border-white/10 bg-black/20 p-3 text-sm leading-6 text-[#c5c9ac]">
                  {checkin.notes}
                </p>
              )}
            </article>
          ))}
        </div>
      )}
    </section>
  );
}

function HistoryMetric({
  icon,
  label,
  value,
}: {
  icon: string;
  label: string;
  value: string;
}) {
  return (
    <div className="rounded-lg bg-black/20 p-3">
      <span className="material-symbols-outlined text-xl text-[#f97316]">
        {icon}
      </span>
      <p className="mt-2 text-xs font-bold text-[#8f9378]">{label}</p>
      <p className="mt-1 truncate font-black text-white">{value}</p>
    </div>
  );
}

function buildTrendData(
  checkins: Checkin[],
  fallback: number,
  liveDate: string,
): TrendPoint[] {
  const values = [...checkins]
    .reverse()
    .map((checkin, index) => ({
      date: checkin.checkin_date || offsetDate(index - checkins.length + 1),
      weight: Number(checkin.current_weight ?? checkin.current_weight_kg),
    }))
    .filter((item) => !Number.isNaN(item.weight) && item.weight > 0)
    .slice(-8);

  if (values.length > 0) {
    const lastIndexForDate = values.findIndex((item) => item.date === liveDate);

    if (lastIndexForDate >= 0) {
      values[lastIndexForDate] = {
        date: liveDate,
        weight: fallback,
      };
      return values;
    }

    return [...values.slice(-7), { date: liveDate, weight: fallback }];
  }

  const base = fallback || 74;
  return [5, 4, 3, 2, 1, 0].map((daysAgo, index) => ({
    date: offsetDate(-daysAgo),
    weight: roundTo(base + (5 - index) * 0.35, 1),
  }));
}

function buildChartPoints(data: TrendPoint[]) {
  const values = data.map((item) => item.weight);

  if (values.length === 0) {
    return "0,220 420,220";
  }

  const min = Math.min(...values);
  const max = Math.max(...values);
  const range = max - min || 1;

  return values
    .map((value, index) => {
      const x = values.length === 1 ? 210 : (index / (values.length - 1)) * 420;
      const y = 220 - ((value - min) / range) * 170;
      return `${x},${y}`;
    })
    .join(" ");
}

function offsetDate(offsetDays: number) {
  const date = new Date();
  date.setDate(date.getDate() + offsetDays);
  return date.toISOString().slice(0, 10);
}

function formatShortDate(value: string) {
  const date = new Date(`${value}T00:00:00`);

  if (Number.isNaN(date.getTime())) {
    return value;
  }

  return `${date.getMonth() + 1}/${date.getDate()}`;
}

function formatLongDate(value: string | undefined) {
  if (!value) {
    return "Date not recorded";
  }

  const date = new Date(`${value}T00:00:00`);

  if (Number.isNaN(date.getTime())) {
    return value;
  }

  return date.toLocaleDateString("en-US", {
    month: "short",
    day: "numeric",
    year: "numeric",
  });
}

function roundTo(value: number, digits: number) {
  const factor = 10 ** digits;
  return Math.round(value * factor) / factor;
}

function parseEnergy(value: string | undefined) {
  if (!value) {
    return "7";
  }

  const number = Number(value);
  if (!Number.isNaN(number)) {
    return String(Math.max(1, Math.min(10, Math.round(number))));
  }

  const normalized = value.toLowerCase();
  if (normalized.includes("low")) return "3";
  if (normalized.includes("high")) return "8";
  if (normalized.includes("excellent")) return "9";
  return "6";
}

function formatNumber(value: number) {
  if (!Number.isFinite(value)) {
    return "0";
  }

  return Number.isInteger(value) ? String(value) : value.toFixed(1);
}

function formatSigned(value: number) {
  if (!Number.isFinite(value)) {
    return "0.0";
  }

  return `${value > 0 ? "+" : ""}${value.toFixed(1)}`;
}


