"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import FitBuddyLogo from "@/components/FitBuddyLogo";

export type AppRailActive =
  | "dashboard"
  | "workouts"
  | "diet"
  | "checkin"
  | "chat"
  | "profile";

const navItems: Array<{
  key: AppRailActive;
  href: string;
  icon: string;
  label: string;
}> = [
  { key: "dashboard", href: "/dashboard", icon: "grid_view", label: "Dashboard" },
  { key: "workouts", href: "/workouts", icon: "fitness_center", label: "Workouts" },
  { key: "diet", href: "/diet", icon: "restaurant", label: "Diet" },
  { key: "checkin", href: "/checkin", icon: "assignment", label: "Check-in" },
  { key: "chat", href: "/chat", icon: "auto_awesome", label: "AI Trainer" },
  { key: "profile", href: "/profile", icon: "person", label: "Profile" },
];

export default function AppRail({
  active,
  onLogout,
}: {
  active: AppRailActive;
  onLogout?: () => void;
}) {
  const router = useRouter();

  function handleLogout() {
    if (onLogout) {
      onLogout();
      return;
    }

    localStorage.removeItem("token");
    localStorage.removeItem("profile_id");
    router.push("/");
  }

  return (
    <>
      <aside className="fixed left-0 top-0 z-50 hidden h-screen w-28 flex-col items-center border-r border-[#33382a] bg-[#151715]/95 px-3 py-6 shadow-2xl backdrop-blur-xl md:flex">
        <Link
          href="/dashboard"
          className="mb-14 flex flex-col items-center transition hover:scale-[1.03]"
          aria-label="Fit Buddy dashboard"
        >
          <FitBuddyLogo variant="mark" className="h-12 w-12" />
          <span className="mt-2 text-center text-[10px] font-black uppercase leading-tight tracking-wide text-[#caf300]">
            Fit Buddy
          </span>
        </Link>

        <nav className="flex flex-1 flex-col items-center gap-5">
          {navItems.map((item) => (
            <RailItem
              key={item.key}
              href={item.href}
              icon={item.icon}
              label={item.label}
              active={active === item.key}
            />
          ))}
        </nav>

        <button
          type="button"
          onClick={handleLogout}
          className="mt-5 flex w-full flex-col items-center gap-1 rounded-2xl px-2 py-3 text-xs font-semibold text-[#c5c9ac] transition hover:bg-[#f97316]/10 hover:text-[#f97316]"
          title="Logout"
        >
          <span className="material-symbols-rounded text-3xl">logout</span>
          <span className="text-center leading-tight">Logout</span>
        </button>
      </aside>

      <nav className="fixed bottom-0 left-0 right-0 z-50 grid h-16 grid-cols-6 border-t border-[#33382a] bg-[#151715]/95 px-1 backdrop-blur-xl md:hidden">
        {navItems.map((item) => (
          <RailItem
            key={item.key}
            href={item.href}
            icon={item.icon}
            label={item.label === "Dashboard" ? "Dash" : item.label}
            active={active === item.key}
            compact
          />
        ))}
      </nav>
    </>
  );
}

function RailItem({
  href,
  icon,
  label,
  active = false,
  compact = false,
}: {
  href: string;
  icon: string;
  label: string;
  active?: boolean;
  compact?: boolean;
}) {
  return (
    <Link
      href={href}
      title={label}
      className={`flex min-w-0 flex-col items-center justify-center gap-1 rounded-2xl text-center transition ${
        compact ? "px-1 py-1" : "w-full px-2 py-3"
      } ${
        active
          ? "bg-[#caf300]/10 font-black text-[#caf300] shadow-[0_0_18px_rgba(202,243,0,0.08)]"
          : "font-semibold text-[#c5c9ac] hover:bg-[#f97316]/10 hover:text-[#f97316]"
      }`}
    >
      <span
        className={`material-symbols-rounded ${compact ? "text-2xl" : "text-3xl"}`}
        style={
          active
            ? {
                fontVariationSettings:
                  "'FILL' 1, 'wght' 500, 'GRAD' 0, 'opsz' 24",
              }
            : undefined
        }
      >
        {icon}
      </span>
      <span className={`${compact ? "text-[10px]" : "text-xs"} leading-tight`}>
        {label}
      </span>
    </Link>
  );
}
