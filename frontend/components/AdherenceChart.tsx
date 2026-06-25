"use client";

import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  ResponsiveContainer,
  CartesianGrid,
  Legend,
} from "recharts";

type Props = {
  checkins: any[];
};

export default function AdherenceChart({ checkins }: Props) {
  const chartData = [...checkins]
    .reverse()
    .map((item, index) => ({
      week: `Week ${index + 1}`,
      workout: item.workout_adherence,
      diet: item.diet_adherence,
    }));

  return (
    <div className="mt-10 rounded-3xl border border-white/10 bg-white/10 p-8 shadow-2xl">
      <h2 className="mb-2 text-3xl font-bold text-emerald-300">
        Consistency Chart
      </h2>

      <p className="mb-6 text-slate-300">
        Track workout and diet adherence over time.
      </p>

      <div className="h-80">
        <ResponsiveContainer width="100%" height="100%">
          <BarChart data={chartData}>
            <CartesianGrid strokeDasharray="3 3" />
            <XAxis dataKey="week" />
            <YAxis domain={[0, 100]} />
            <Tooltip />
            <Legend />
            <Bar dataKey="workout" name="Workout %" />
            <Bar dataKey="diet" name="Diet %" />
          </BarChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
}