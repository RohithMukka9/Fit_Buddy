import Navbar from "../Navbar";

export default function DashboardHeader({ trainerReport, onLogout, onCreateAnotherProfile }: any) {
  return (
    <div className="mb-8 rounded-3xl border border-emerald-400/20 bg-emerald-400/10 p-8 shadow-2xl backdrop-blur-xl">
      <div className="flex items-start justify-between gap-6">
        <div>
          <h1 className="text-4xl font-bold text-emerald-300">Welcome {trainerReport.profile.name} 👋</h1>
          <p className="mt-2 text-slate-300">Your personalized Fit Buddy dashboard.</p>
        </div>

        <div className="flex items-center gap-3">
          <button onClick={onCreateAnotherProfile} className="rounded-xl bg-white/10 px-4 py-2 text-white">Create Profile</button>
          <button onClick={onLogout} className="rounded-xl bg-transparent border border-white/10 px-4 py-2 text-white">Logout</button>
        </div>
      </div>
    </div>
  );
}
