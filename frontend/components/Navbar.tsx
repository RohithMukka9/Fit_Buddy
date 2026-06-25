import Link from "next/link";
import FitBuddyLogo from "@/components/FitBuddyLogo";

type NavbarProps = {
  isLoggedIn?: boolean;
  onLogout?: () => void;
};

export default function Navbar({ isLoggedIn = false, onLogout }: NavbarProps) {
  return (
    <nav className="fixed left-0 top-0 z-50 w-full border-b border-white/10 bg-slate-950/80 backdrop-blur-xl">
      <div className="mx-auto flex max-w-7xl items-center justify-between px-6 py-4 text-white">
        <Link href="/" className="transition hover:scale-[1.02]" aria-label="Fit Buddy home">
          <FitBuddyLogo />
        </Link>

        <div className="flex items-center gap-4">
          {isLoggedIn ? (
            <>
              <Link
                href="/chat"
                className="rounded-xl px-4 py-2 text-sm font-semibold text-slate-300 hover:bg-white/10 hover:text-white"
              >
                AI Trainer
              </Link>
              
              <Link
                href="/dashboard"
                className="rounded-xl px-4 py-2 text-sm font-semibold text-slate-300 hover:bg-white/10 hover:text-white"
              >
                Dashboard
              </Link>

              <Link
                href="/profile"
                className="rounded-xl px-4 py-2 text-sm font-semibold text-slate-300 hover:bg-white/10 hover:text-white"
              >
                Profile
              </Link>

              <Link
                href="/checkin"
                className="rounded-xl px-4 py-2 text-sm font-semibold text-slate-300 hover:bg-white/10 hover:text-white"
              >
                Check-In
              </Link>

              <button
                onClick={onLogout}
                className="rounded-xl bg-emerald-400 px-4 py-2 text-sm font-bold text-slate-950 hover:bg-emerald-300"
              >
                Logout
              </button>
            </>
          ) : (
            <>
              <Link
                href="/signin"
                className="rounded-xl px-4 py-2 text-sm font-semibold text-slate-300 hover:bg-white/10 hover:text-white"
              >
                Sign In
              </Link>

              <Link
                href="/signup"
                className="rounded-xl bg-emerald-400 px-4 py-2 text-sm font-bold text-slate-950 hover:bg-emerald-300"
              >
                Sign Up
              </Link>
            </>
          )}
        </div>
      </div>
    </nav>
  );
}
