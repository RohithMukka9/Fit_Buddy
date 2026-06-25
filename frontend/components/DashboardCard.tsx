type DashboardCardProps = {
  title: string;
  value: string | number;
};

export default function DashboardCard({ title, value }: DashboardCardProps) {
  return (
    <div className="rounded-3xl border border-white/10 bg-white/5 p-6 text-center shadow-xl backdrop-blur">
      <h3 className="text-lg text-slate-300">{title}</h3>

      <p className="mt-3 text-4xl font-bold text-emerald-300">
        {value}
      </p>
    </div>
  );
}