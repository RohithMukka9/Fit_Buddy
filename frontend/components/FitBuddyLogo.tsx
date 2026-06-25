import Image from "next/image";

type FitBuddyLogoProps = {
  variant?: "mark" | "wordmark";
  className?: string;
  showTagline?: boolean;
};

export default function FitBuddyLogo({
  variant = "wordmark",
  className = "",
  showTagline = false,
}: FitBuddyLogoProps) {
  if (variant === "mark") {
    return (
      <Image
        src="/brand/fit-buddy-mark.svg"
        alt="Fit Buddy"
        width={48}
        height={48}
        priority
        className={className}
      />
    );
  }

  return (
    <span className={`inline-flex items-center gap-3 ${className}`}>
      <Image
        src="/brand/fit-buddy-mark.svg"
        alt=""
        width={42}
        height={42}
        priority
        aria-hidden="true"
      />
      <span className="flex min-w-0 flex-col">
        <span className="text-xl font-black italic leading-none tracking-tight text-white">
          Fit Buddy
        </span>
        {showTagline && (
          <span className="mt-1 text-[10px] font-black uppercase tracking-[0.18em] text-[#caf300]">
            Your AI Fitness Companion
          </span>
        )}
      </span>
    </span>
  );
}
