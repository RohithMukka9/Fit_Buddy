type InputProps = {
  label: string;
  name: string;
  value: string;
  onChange: (e: React.ChangeEvent<HTMLInputElement>) => void;
  type?: string;
};

export default function Input({
  label,
  name,
  value,
  onChange,
  type = "text",
}: InputProps) {
  return (
    <label className="block">
      <span className="mb-2 block text-sm font-semibold text-[#c5c9ac]">
        {label}
      </span>

      <input
        required
        type={type}
        name={name}
        value={value}
        onChange={onChange}
        className="w-full rounded-xl border border-white/10 bg-[#111418] px-4 py-3 text-white outline-none transition placeholder:text-[#8f9378] hover:border-[#f97316]/40 focus:border-[#f97316]"
      />
    </label>
  );
}
