"use client";

import {
  LineChart,
  Line,
  XAxis,
  YAxis,
  Tooltip,
  ResponsiveContainer,
  CartesianGrid,
} from "recharts";

type Props = {
  checkins: any[];
};

export default function WeightProgressChart({ checkins }: Props) {
  const chartData = [...checkins]
    .reverse()
    .map((item, index) => ({
      week: `Week ${index + 1}`,
      weight: item.current_weight,
    }));

  return (
    <div className="mt-10 rounded-3xl border border-white/10 bg-white/10 p-8 shadow-2xl">
      <h2 className="mb-2 text-3xl font-bold text-emerald-300">
        Weight Progress Chart
      </h2>

      <p className="mb-6 text-slate-300">
        Track how your body weight changes over time.
      </p>

      <div className="h-80 min-h-80 w-full min-w-0">
        <ResponsiveContainer width="100%" height="100%">
          <LineChart data={chartData}>
            <CartesianGrid strokeDasharray="3 3" />
            <XAxis dataKey="week" />
            <YAxis />
            <Tooltip />
            <Line
              type="monotone"
              dataKey="weight"
              strokeWidth={3}
              dot={{ r: 5 }}
            />
          </LineChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
}