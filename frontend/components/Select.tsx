type SelectProps = {
  label: string;
  name: string;
  value: string;
  onChange: (e: React.ChangeEvent<HTMLSelectElement>) => void;
  options: ReadonlyArray<ReadonlyArray<string>>;
};

export default function Select({
  label,
  name,
  value,
  onChange,
  options,
}: SelectProps) {
  return (
    <label className="block">
      <span className="mb-2 block text-sm font-semibold text-[#c5c9ac]">
        {label}
      </span>

      <select
        name={name}
        value={value}
        onChange={onChange}
        className="w-full rounded-xl border border-white/10 bg-[#111418] px-4 py-3 text-white outline-none transition hover:border-[#f97316]/40 focus:border-[#f97316]"
      >
        {options.map(([value, label]) => (
          <option key={value} value={value}>
            {label}
          </option>
        ))}
      </select>
    </label>
  );
}
