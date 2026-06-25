"use client";

import { API_BASE_URL, apiUrl } from "@/lib/api";
import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import TrainerDashboard from "@/components/TrainerDashboard";

export default function DashboardPage() {
  const router = useRouter();
  const [trainerReport, setTrainerReport] = useState<any>(null);
  const [checkins, setCheckins] = useState<any[]>([]);
  const [profileId, setProfileId] = useState<number | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    async function loadDashboard() {
      const token = localStorage.getItem("token");

      if (!token) {
        router.push("/signin");
        return;
      }

      const meResponse = await fetch(
        `${API_BASE_URL}/me?token=${token}`
      );

      if (!meResponse.ok) {
        localStorage.removeItem("token");
        localStorage.removeItem("profile_id");
        router.push("/signin");
        return;
      }

      const meData = await meResponse.json();

      localStorage.setItem("profile_id", String(meData.id));
      setProfileId(meData.id);

      const reportResponse = await fetch(
        `${API_BASE_URL}/trainer-report/${meData.id}`
      );

      const reportData = await reportResponse.json();

      setTrainerReport(reportData);
      setLoading(false);

      const checkinsResponse = await fetch(
        `${API_BASE_URL}/checkins/${meData.id}`,
      );

      const checkinsData = await checkinsResponse.json();

      setCheckins(checkinsData);
    }

    loadDashboard();
  }, [router]);

  function handleLogout() {
    localStorage.removeItem("token");
    localStorage.removeItem("profile_id");
    router.push("/");
  }

  if (loading) {
    return (
      <main className="flex min-h-screen items-center justify-center bg-[#0a0a0a] text-white">
        <div className="rounded-2xl border border-white/10 bg-[#121212]/80 p-8 text-center shadow-2xl">
          <div className="mx-auto mb-5 h-12 w-12 animate-spin rounded-full border-4 border-[#caf300]/30 border-t-[#f97316]" />
          <h1 className="text-2xl font-black text-[#caf300]">
            Loading your trainer dashboard...
          </h1>
        </div>
      </main>
    );
  }

  if (!trainerReport) {
    return null;
  }

  return (
    <TrainerDashboard
      trainerReport={trainerReport}
      checkins={checkins}
      profileId={profileId}
      onLogout={handleLogout}
    />
  );
}


