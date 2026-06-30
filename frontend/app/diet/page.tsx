"use client";

import { apiUrl } from "@/lib/api";
import { useEffect, useMemo, useState } from "react";
import { useRouter } from "next/navigation";
import AppRail from "@/components/AppRail";
import MappedImage from "@/components/MappedImage";
import { getMealImage, MEAL_FALLBACK_IMAGE } from "@/lib/imageMaps";

type MealEntry = {
  food_items?: string;
  text?: string;
  calories?: number;
  protein_g?: number;
  carbs_g?: number;
  fats_g?: number;
  notes?: string | null;
};

const mealConfig = [
  ["breakfast", "Breakfast", "wb_sunny"],
  ["lunch", "Lunch", "light_mode"],
  ["snacks", "Snack", "nutrition"],
  ["dinner", "Dinner", "room_service"],
] as const;

export default function DietPage() {
  const router = useRouter();
  const [profileId, setProfileId] = useState<number | null>(null);
  const [dietPlan, setDietPlan] = useState<any>(null);
  const [adaptiveDiet, setAdaptiveDiet] = useState<any>(null);
  const [nutritionSummary, setNutritionSummary] = useState<any>(null);
  const [selectedDay, setSelectedDay] = useState(1);
  const [mealCount, setMealCount] = useState(4);
  const [selectedMealTypes, setSelectedMealTypes] = useState<string[]>([
    "breakfast",
    "lunch",
    "snacks",
    "dinner",
  ]);
  const [mealInputs, setMealInputs] = useState<Record<string, any>>({});
  const [waterInput, setWaterInput] = useState("0.5");
  const [savingKey, setSavingKey] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  const today = new Date().toISOString().slice(0, 10);

  useEffect(() => {
    async function loadDiet() {
      const token = localStorage.getItem("token");

      if (!token) {
        router.push("/signin");
        return;
      }

      try {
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

        const [reportResponse, nutritionResponse] = await Promise.all([
          fetch(apiUrl(`/trainer-report/${meData.id}`)),
          fetch(apiUrl(`/nutrition-logs/${meData.id}?date=${today}`)),
        ]);

        const reportData = await reportResponse.json();
        setDietPlan(reportData.diet_plan);
        setAdaptiveDiet(reportData.adaptive_diet || reportData.diet_plan?.adaptive_diet || null);

        const firstDay = reportData.diet_plan?.daily_meal_suggestions?.[0]?.day_number;
        if (firstDay) {
          setSelectedDay(firstDay);
        }

        if (nutritionResponse.ok) {
          setNutritionSummary(await nutritionResponse.json());
        }
      } finally {
        setLoading(false);
      }
    }

    loadDiet();
  }, [router, today]);

  async function refreshNutrition(nextProfileId = profileId) {
    if (!nextProfileId) return;

    const response = await fetch(
      apiUrl(`/nutrition-logs/${nextProfileId}?date=${today}`),
    );

    if (response.ok) {
      setNutritionSummary(await response.json());
    }
  }

  function updateMealInput(key: string, field: string, value: string) {
    setMealInputs((current) => ({
      ...current,
      [key]: {
        ...current[key],
        [field]: value,
      },
    }));
  }

  function updateMealStatus(key: string, value: string) {
    setMealInputs((current) => {
      if (value === "taken") {
        return {
          ...current,
          [key]: {
            status: value,
          },
        };
      }

      return {
        ...current,
        [key]: {
          ...current[key],
          status: value,
          calories: "",
          protein_g: "",
          carbs_g: "",
          fats_g: "",
        },
      };
    });
  }

  function toggleMealType(mealType: string) {
    setSelectedMealTypes((current) => {
      const exists = current.includes(mealType);
      const next = exists
        ? current.filter((item) => item !== mealType)
        : [...current, mealType];

      return mealConfig
        .map(([key]) => key)
        .filter((key) => next.includes(key))
        .slice(0, mealCount);
    });
  }

  function handleMealCount(value: number) {
    setMealCount(value);
    setSelectedMealTypes((current) => {
      const ordered = mealConfig.map(([key]) => key);
      const selected = ordered.filter((key) => current.includes(key));

      if (selected.length >= value) {
        return selected.slice(0, value);
      }

      const additions = ordered.filter((key) => !selected.includes(key));
      return [...selected, ...additions].slice(0, value);
    });
  }

  async function logMeal(mealType: string, entry: MealEntry, key: string) {
    const storedProfileId = profileId ?? Number(localStorage.getItem("profile_id"));
    if (!storedProfileId) return;

    const input = mealInputs[key] || {};
    const status = input.status || "taken";
    const skipped = status === "skipped";

    setSavingKey(key);

    try {
      const response = await fetch(apiUrl("/nutrition-logs"), {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({
          profile_id: storedProfileId,
          log_date: today,
          meal_type: mealType,
          meal_name: entry.food_items || entry.text || mealType,
          planned_text: entry.text || entry.food_items || "",
          status,
          calories: skipped ? 0 : Number(input.calories || entry.calories || 0),
          protein_g: skipped ? 0 : Number(input.protein_g || entry.protein_g || 0),
          carbs_g: skipped ? 0 : Number(input.carbs_g || entry.carbs_g || 0),
          fats_g: skipped ? 0 : Number(input.fats_g || entry.fats_g || 0),
          water_liters: 0,
        }),
      });

      if (response.ok) {
        setMealInputs((current) => ({
          ...current,
          [key]: {
            status: "taken",
          },
        }));
        await refreshNutrition(storedProfileId);
      }
    } finally {
      setSavingKey(null);
    }
  }

  async function logWater() {
    const storedProfileId = profileId ?? Number(localStorage.getItem("profile_id"));
    if (!storedProfileId) return;

    setSavingKey("water");

    try {
      const response = await fetch(apiUrl("/nutrition-logs"), {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({
          profile_id: storedProfileId,
          log_date: today,
          meal_type: "water",
          meal_name: "Water",
          planned_text: "Water intake",
          status: "taken",
          calories: 0,
          protein_g: 0,
          carbs_g: 0,
          fats_g: 0,
          water_liters: Number(waterInput || 0),
        }),
      });

      if (response.ok) {
        await refreshNutrition(storedProfileId);
      }
    } finally {
      setSavingKey(null);
    }
  }

  const dayOptions = dietPlan?.daily_meal_suggestions || [];
  const selectedPlan = useMemo(
    () =>
      dayOptions.find((day: any) => Number(day.day_number) === Number(selectedDay)) ||
      dayOptions[0],
    [dayOptions, selectedDay],
  );

  const baseTargets = nutritionSummary?.targets || {
    calories: dietPlan?.daily_calories ?? 0,
    protein_g: dietPlan?.macros?.protein_g ?? 0,
    carbs_g: dietPlan?.macros?.carbs_g ?? 0,
    fats_g: dietPlan?.macros?.fats_g ?? 0,
    water_liters: 0,
  };
  const targets = {
    ...baseTargets,
    calories: adaptiveDiet?.applied ? adaptiveDiet.final_calories : baseTargets.calories,
    protein_g: adaptiveDiet?.protein_g ?? baseTargets.protein_g,
    carbs_g: adaptiveDiet?.applied ? adaptiveDiet.carbs_g : baseTargets.carbs_g,
    fats_g: adaptiveDiet?.fats_g ?? baseTargets.fats_g,
  };
  const plannedMeals = useMemo(
    () => buildBalancedPlannedMeals(selectedPlan, selectedMealTypes, targets),
    [selectedPlan, selectedMealTypes, targets],
  );
  const metrics = buildDisplayedMetrics(nutritionSummary, targets, mealInputs, plannedMeals);

  if (loading) {
    return (
      <main className="flex min-h-screen items-center justify-center bg-[#0a0a0a] text-white">
        Loading diet plan...
      </main>
    );
  }

  return (
    <main className="min-h-screen bg-[#0a0a0a] text-[#e5e2e1]">
      <AppRail active="diet" />
      <section className="min-h-screen px-4 py-8 pb-24 md:ml-28 md:px-8">
        <div className="mx-auto max-w-7xl">
          <header className="mb-8 flex flex-col gap-4 md:flex-row md:items-end md:justify-between">
            <div>
              <h1 className="text-3xl font-black text-white md:text-4xl">
                Today&apos;s Meal Plan
              </h1>
              <p className="mt-2 text-[#c5c9ac]">
                Daily targets are based on your profile, goal, body weight, and activity level.
              </p>
            </div>
            <div className="flex flex-wrap gap-3">
              <select
                value={selectedDay}
                onChange={(event) => setSelectedDay(Number(event.target.value))}
                className="rounded-xl border border-white/10 bg-[#201f1f] px-4 py-3 text-white outline-none focus:border-[#caf300]"
              >
                {dayOptions.map((day: any) => (
                  <option key={day.day_number} value={day.day_number}>
                    {day.day_name || `Day ${day.day_number}`}
                  </option>
                ))}
              </select>
            </div>
          </header>

          <section className="mb-5 rounded-2xl border border-white/10 bg-[#121212]/70 p-5 shadow-2xl">
            <div className="flex flex-col gap-4 lg:flex-row lg:items-center lg:justify-between">
              <div>
                <h2 className="text-xl font-black text-white">Meal pattern</h2>
                <p className="mt-1 text-sm text-[#c5c9ac]">
                  Choose how many meals you want today. Planned portions are scaled so taken-as-planned reaches your daily targets.
                </p>
              </div>
              <select
                value={mealCount}
                onChange={(event) => handleMealCount(Number(event.target.value))}
                className="rounded-xl border border-white/10 bg-[#201f1f] px-4 py-3 text-white outline-none focus:border-[#caf300]"
              >
                <option value={2}>2 meals</option>
                <option value={3}>3 meals</option>
                <option value={4}>4 meals</option>
              </select>
            </div>
            <div className="mt-4 grid gap-3 sm:grid-cols-4">
              {mealConfig.map(([mealType, label, icon]) => (
                <button
                  key={mealType}
                  type="button"
                  onClick={() => toggleMealType(mealType)}
                  className={`flex items-center justify-center gap-2 rounded-xl border px-4 py-3 text-sm font-black transition ${
                    selectedMealTypes.includes(mealType)
                      ? "border-[#caf300]/50 bg-[#caf300]/10 text-[#caf300]"
                      : "border-white/10 bg-black/20 text-[#c5c9ac]"
                  }`}
                >
                  <span className="material-symbols-outlined text-lg">{icon}</span>
                  {label}
                </button>
              ))}
            </div>
          </section>

          <AdaptiveDietBanner adaptiveDiet={adaptiveDiet} />

          <div className="grid gap-5 lg:grid-cols-5">
            <MetricCard label="Calories" metric={metrics.calories} target={targets.calories} unit="kcal" color="#caf300" />
            <MetricCard label="Protein" metric={metrics.protein} target={targets.protein_g} unit="g" color="#4edea3" />
            <MetricCard label="Carbs" metric={metrics.carbs} target={targets.carbs_g} unit="g" color="#f97316" />
            <MetricCard label="Fats" metric={metrics.fats} target={targets.fats_g} unit="g" color="#facc15" />
            <MetricCard label="Water" metric={metrics.water} target={targets.water_liters} unit="L" color="#60a5fa" />
          </div>

          <div className="mt-5 grid gap-5 lg:grid-cols-[1fr_320px]">
            <div className="grid gap-5 lg:grid-cols-2">
              {plannedMeals.map(({ mealType, title, icon, entry }) => {
                const inputKey = `${selectedDay}-${mealType}-0`;

                return (
                  <MealCard
                    key={inputKey}
                    inputKey={inputKey}
                    title={title}
                    mealType={mealType}
                    icon={icon}
                    entry={entry}
                    input={mealInputs[inputKey] || {}}
                    saving={savingKey === inputKey}
                    onInput={updateMealInput}
                    onStatus={updateMealStatus}
                    onLog={() => logMeal(mealType, entry, inputKey)}
                  />
                );
              })}
            </div>

            <aside className="rounded-2xl border border-white/10 bg-[#121212]/70 p-5 shadow-2xl backdrop-blur-xl">
              <div className="flex items-center gap-3">
                <span className="material-symbols-outlined text-3xl text-[#60a5fa]">
                  water_drop
                </span>
                <div>
                  <h2 className="text-xl font-black text-white">Water intake</h2>
                  <p className="mt-1 text-[#c5c9ac]">
                    Target: <span className="font-black text-[#60a5fa]">{targets.water_liters}</span> L per day
                  </p>
                </div>
              </div>
              <div className="mt-8 rounded-xl border border-white/10 bg-black/20 p-4">
                <p className="text-sm text-[#c5c9ac]">
                  Formula: 35 ml per kg body weight, with a 2.0 L minimum.
                </p>
                <div className="mt-4 flex gap-3">
                  <input
                    type="number"
                    min="0"
                    step="0.1"
                    value={waterInput}
                    onChange={(event) => setWaterInput(event.target.value)}
                    className="min-w-0 flex-1 rounded-xl border border-white/10 bg-[#111418] px-4 py-3 text-white outline-none focus:border-[#caf300]/60"
                  />
                  <button
                    type="button"
                    onClick={logWater}
                    disabled={savingKey === "water"}
                    className="rounded-xl bg-[#60a5fa] px-4 py-3 font-black text-[#07101f] disabled:opacity-50"
                  >
                    Log L
                  </button>
                </div>
              </div>
              <div className="mt-6 border-t border-white/10 pt-6 text-sm leading-6 text-[#c5c9ac]">
                Calorie and macro meters compare what you log today with your daily targets.
              </div>
            </aside>
          </div>
        </div>
      </section>
    </main>
  );
}

function MetricCard({
  label,
  metric,
  target,
  unit,
  color,
}: {
  label: string;
  metric: any;
  target: number;
  unit: string;
  color: string;
}) {
  const current = Number(metric?.current ?? 0);
  const targetValue = Number(metric?.target ?? target ?? 0);
  const percent = Math.max(0, Math.min(100, Math.round(Number(metric?.percent ?? 0))));

  return (
    <section className="rounded-2xl border border-white/10 bg-[#121212]/70 p-5 shadow-2xl backdrop-blur-xl">
      <p className="text-sm font-bold text-[#c5c9ac]">{label}</p>
      <p className="mt-3 text-3xl font-black text-white">
        {formatNumber(current)}
        <span className="text-lg text-[#8f9378]"> / {formatNumber(targetValue)} {unit}</span>
      </p>
      <div className="mt-4 h-2 overflow-hidden rounded-full bg-[#353534]">
        <div className="h-full rounded-full" style={{ width: `${percent}%`, backgroundColor: color }} />
      </div>
      <p className="mt-2 text-sm font-black" style={{ color }}>
        {percent}%
      </p>
    </section>
  );
}

function AdaptiveDietBanner({ adaptiveDiet }: { adaptiveDiet: any }) {
  if (!adaptiveDiet) {
    return null;
  }

  return (
    <section className="mb-5 rounded-2xl border border-[#f97316]/30 bg-[#f97316]/10 p-5 shadow-2xl">
      <div className="flex flex-col gap-4 lg:flex-row lg:items-center lg:justify-between">
        <div className="flex items-start gap-3">
          <span className="material-symbols-rounded text-3xl text-[#f97316]">
            local_fire_department
          </span>
          <div>
            <h2 className="text-xl font-black text-white">
              Smart diet adjustment
            </h2>
            <p className="mt-1 max-w-3xl text-sm leading-6 text-[#c5c9ac]">
              {adaptiveDiet.reason ||
                "Sync a wearable to personalize calories and carbs from activity and recovery."}
            </p>
          </div>
        </div>

        <div className="grid grid-cols-3 gap-3 text-center">
          <DietAdjustTile label="Base" value={`${adaptiveDiet.base_calories || 0}`} />
          <DietAdjustTile
            label="Wearable"
            value={`${adaptiveDiet.wearable_adjustment > 0 ? "+" : ""}${adaptiveDiet.wearable_adjustment || 0}`}
          />
          <DietAdjustTile label="Final" value={`${adaptiveDiet.final_calories || adaptiveDiet.base_calories || 0}`} accent />
        </div>
      </div>
    </section>
  );
}

function DietAdjustTile({
  label,
  value,
  accent = false,
}: {
  label: string;
  value: string;
  accent?: boolean;
}) {
  return (
    <div className="rounded-xl border border-white/10 bg-black/25 px-4 py-3">
      <p className="text-xs font-bold uppercase tracking-wide text-[#c5c9ac]">
        {label}
      </p>
      <p className={`mt-1 text-2xl font-black ${accent ? "text-[#caf300]" : "text-white"}`}>
        {value}
      </p>
      <p className="text-xs text-[#8f9378]">kcal</p>
    </div>
  );
}

function MealCard({
  inputKey,
  title,
  mealType,
  icon,
  entry,
  input,
  saving,
  onInput,
  onStatus,
  onLog,
}: {
  inputKey: string;
  title: string;
  mealType: string;
  icon: string;
  entry: MealEntry;
  input: any;
  saving: boolean;
  onInput: (key: string, field: string, value: string) => void;
  onStatus: (key: string, value: string) => void;
  onLog: () => void;
}) {
  const text = entry.text || entry.food_items || title;

  return (
    <section className="overflow-hidden rounded-2xl border border-white/10 bg-[#121212]/70 shadow-2xl backdrop-blur-xl">
      <div className="grid gap-0 sm:grid-cols-[150px_1fr]">
        <MappedImage
          src={getMealImage(text)}
          alt={text}
          fallbackSrc={MEAL_FALLBACK_IMAGE}
          className="h-40 w-full bg-[#1c1b1b] object-cover sm:h-full"
        />

        <div className="min-w-0 p-4">
          <div className="flex items-center gap-3">
            <span className="material-symbols-outlined text-[#caf300]">{icon}</span>
            <p className="font-bold text-[#caf300]">{title}</p>
          </div>
          <h2 className="mt-3 line-clamp-3 break-words text-lg font-black leading-snug text-white sm:text-xl">
            {text}
          </h2>
          <p className="mt-3 text-sm text-[#c5c9ac]">
            Mark the planned meal as taken, less, higher, or skipped.
          </p>

          <div className="mt-4 grid gap-2 sm:grid-cols-2">
            <select
              value={input.status || "taken"}
              onChange={(event) => onStatus(inputKey, event.target.value)}
              className="rounded-lg border border-white/10 bg-[#111418] px-3 py-2 text-sm text-white outline-none focus:border-[#caf300]/60"
            >
              <option value="taken">Taken as planned</option>
              <option value="less">Ate less</option>
              <option value="high">Ate more</option>
              <option value="skipped">Skipped</option>
            </select>
            <input
              value={mealType}
              readOnly
              className="rounded-lg border border-white/10 bg-black/20 px-3 py-2 text-sm text-[#c5c9ac]"
            />
          </div>

          <div className="mt-3 grid grid-cols-2 gap-2">
            <MacroInput label="Calories" field="calories" value={input.calories ?? entry.calories ?? ""} inputKey={inputKey} onInput={onInput} />
            <MacroInput label="Protein" field="protein_g" value={input.protein_g ?? entry.protein_g ?? ""} inputKey={inputKey} onInput={onInput} />
            <MacroInput label="Carbs" field="carbs_g" value={input.carbs_g ?? entry.carbs_g ?? ""} inputKey={inputKey} onInput={onInput} />
            <MacroInput label="Fats" field="fats_g" value={input.fats_g ?? entry.fats_g ?? ""} inputKey={inputKey} onInput={onInput} />
          </div>

          <button
            type="button"
            onClick={onLog}
            disabled={saving}
            className="mt-4 w-full rounded-xl bg-[#caf300] px-4 py-3 font-black text-[#171e00] transition hover:bg-[#d8ff2a] disabled:opacity-50"
          >
            {saving ? "Logging..." : "Log meal"}
          </button>
        </div>
      </div>
    </section>
  );
}

function MacroInput({
  label,
  field,
  value,
  inputKey,
  onInput,
}: {
  label: string;
  field: string;
  value: string | number;
  inputKey: string;
  onInput: (key: string, field: string, value: string) => void;
}) {
  return (
    <label className="text-xs font-bold text-[#c5c9ac]">
      {label}
      <input
        type="number"
        min="0"
        step="0.1"
        value={value}
        onChange={(event) => onInput(inputKey, field, event.target.value)}
        className="mt-1 w-full rounded-lg border border-white/10 bg-[#111418] px-3 py-2 text-sm text-white outline-none focus:border-[#caf300]/60"
      />
    </label>
  );
}

function normalizeMealEntry(entry: any, fallback: string): MealEntry {
  if (!entry) {
    return { text: fallback };
  }

  if (typeof entry === "string") {
    return { text: entry };
  }

  return entry;
}

function buildBalancedPlannedMeals(
  selectedPlan: any,
  selectedMealTypes: string[],
  targets: any,
) {
  const baseWeights: Record<string, number> = {
    breakfast: 0.25,
    lunch: 0.35,
    snacks: 0.15,
    dinner: 0.35,
  };
  const selectedWeightTotal = selectedMealTypes.reduce(
    (sum, mealType) => sum + (baseWeights[mealType] || 1),
    0,
  ) || selectedMealTypes.length || 1;

  return mealConfig
    .filter(([mealType]) => selectedMealTypes.includes(mealType))
    .map(([mealType, title, icon]) => {
      const entries = selectedPlan?.meals?.[mealType] || [];
      const rawEntry = normalizeMealEntry(entries[0], title);
      const ratio = (baseWeights[mealType] || 1) / selectedWeightTotal;

      return {
        mealType,
        title,
        icon,
        entry: {
          ...rawEntry,
          calories: roundTo(Number(targets.calories || 0) * ratio, 0),
          protein_g: roundTo(Number(targets.protein_g || 0) * ratio, 1),
          carbs_g: roundTo(Number(targets.carbs_g || 0) * ratio, 1),
          fats_g: roundTo(Number(targets.fats_g || 0) * ratio, 1),
        },
      };
    });
}

function buildDisplayedMetrics(
  nutritionSummary: any,
  targets: any,
  mealInputs: Record<string, any>,
  plannedMeals: Array<{ mealType: string; entry: MealEntry }>,
) {
  const baseTotals = nutritionSummary?.totals || {};
  const pendingTotals = Object.entries(mealInputs).reduce(
    (acc, [key, input]) => {
      if (!input || input.status === "taken" || input.status === "skipped") {
        return acc;
      }

      const plannedMeal = plannedMeals.find(({ mealType }) => key.includes(`-${mealType}-`));
      const fallback = plannedMeal?.entry || {};

      return {
        calories: acc.calories + Number(input.calories || fallback.calories || 0),
        protein_g: acc.protein_g + Number(input.protein_g || fallback.protein_g || 0),
        carbs_g: acc.carbs_g + Number(input.carbs_g || fallback.carbs_g || 0),
        fats_g: acc.fats_g + Number(input.fats_g || fallback.fats_g || 0),
      };
    },
    { calories: 0, protein_g: 0, carbs_g: 0, fats_g: 0 },
  );

  const totals = {
    calories: Number(baseTotals.calories || 0) + pendingTotals.calories,
    protein_g: Number(baseTotals.protein_g || 0) + pendingTotals.protein_g,
    carbs_g: Number(baseTotals.carbs_g || 0) + pendingTotals.carbs_g,
    fats_g: Number(baseTotals.fats_g || 0) + pendingTotals.fats_g,
    water_liters: Number(baseTotals.water_liters || 0),
  };

  return {
    calories: buildMetric(totals.calories, targets.calories),
    protein: buildMetric(totals.protein_g, targets.protein_g),
    carbs: buildMetric(totals.carbs_g, targets.carbs_g),
    fats: buildMetric(totals.fats_g, targets.fats_g),
    water: nutritionSummary?.metrics?.water || buildMetric(totals.water_liters, targets.water_liters),
  };
}

function buildMetric(current: number, target: number) {
  const safeTarget = Number(target || 0);

  return {
    current: roundTo(current, 1),
    target: safeTarget,
    percent: safeTarget ? Math.max(0, Math.min(100, Math.round((current / safeTarget) * 100))) : 0,
  };
}

function roundTo(value: number, digits: number) {
  const factor = 10 ** digits;
  return Math.round(value * factor) / factor;
}

function formatNumber(value: number) {
  if (!Number.isFinite(value)) {
    return "0";
  }

  return Number.isInteger(value) ? String(value) : value.toFixed(1);
}


