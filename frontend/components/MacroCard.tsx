type MacroCardProps = {
  title: string;
  value: string | number;
};

export default function MacroCard({ title, value }: MacroCardProps) {
  return (
    <div className="rounded-2xl bg-slate-900/70 p-5 text-center">
      <h4 className="text-sm text-slate-400">{title}</h4>

      <p className="mt-2 text-2xl font-bold text-emerald-300">
        {value}
      </p>
    </div>
  );
}