"use client";

import { apiUrl } from "@/lib/api";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  useEffect,
  useRef,
  useState,
  type ChangeEvent,
  type FormEvent,
} from "react";
import AppRail from "@/components/AppRail";
import {
  DIET_OPTIONS,
  GOAL_OPTIONS,
  LEVEL_OPTIONS,
  WORKOUT_DAY_OPTIONS,
  labelizeProfileValue,
  targetWeightForGoal,
} from "@/lib/profileOptions";

type UserData = {
  id: number;
  name: string;
  email: string;
};

type ProfileData = {
  id?: number;
  name: string;
  email?: string;
  age: number;
  gender: string;
  height_cm: number;
  weight_kg: number;
  goal: string;
  activity_level: string;
  diet_preference: string;
  injuries?: string | null;
  experience_level: string;
  workout_days: number;
};

type TrainerReport = {
  profile: ProfileData;
  progress_analytics?: {
    current_streak?: number;
  };
};

type FormState = {
  name: string;
  age: string;
  gender: string;
  height_cm: string;
  weight_kg: string;
  goal: string;
  activity_level: string;
  experience_level: string;
  diet_preference: string;
  injuries: string;
  workout_days: string;
};

type PasswordFormState = {
  currentPassword: string;
  newPassword: string;
  confirmPassword: string;
};

type WhoopAnalysis = {
  source: {
    filename: string;
    rows_analyzed: number;
    columns_detected: string[];
  };
  whoop: {
    readiness_score: number | null;
    recovery_score: number | null;
    strain_score: number | null;
    sleep_score: number | null;
    hrv_avg: number | null;
    resting_hr_avg: number | null;
    activity_rows_detected: number;
  };
  fit_buddy: {
    workout_consistency: number;
    diet_consistency: number;
    completed_workout_days: number;
    target_workout_days: number;
    logged_diet_days: number;
  };
  overall_score: number;
  summary: string;
  recommendations: string[];
};

type WearableMetric = {
  date: string;
  oura_readiness_score: number | null;
  average_hr: number | null;
  lowest_sleep_hr: number | null;
  sleep_minutes: number | null;
  sleep_score: number | null;
  recovery_score: number | null;
  hrv: number | null;
  resting_hr: number | null;
  strain: number | null;
  steps: number | null;
  calories_burned: number | null;
  active_minutes: number | null;
  weight_kg: number | null;
  synced_at: string;
};

type WearableWorkout = {
  workout_type: string | null;
  started_at: string | null;
  ended_at: string | null;
  duration_minutes: number | null;
  calories: number | null;
  avg_hr: number | null;
  max_hr: number | null;
  strain: number | null;
  synced_at: string;
};

type WearableProviderStatus = {
  connected: boolean;
  configured: boolean;
  provider: string | null;
  last_synced_at: string | null;
  latest_metrics: WearableMetric | null;
  latest_sleep?: WearableMetric | null;
  latest_workout: WearableWorkout | null;
};

const wearableProviders = [
  {
    provider: "whoop",
    name: "WHOOP",
    description: "Sync recovery, sleep, strain, workouts, and body measurements into Fit Buddy.",
  },
  {
    provider: "fitbit",
    name: "Fitbit",
    description: "Sync Fitbit health data through Google Health API, including sleep, steps, active minutes, calories burned, weight, heart rate, and workouts.",
  },
  {
    provider: "oura",
    name: "Oura Ring",
    description: "Choose which Oura data to share. Sync Now shows your latest sleep, readiness, activity, heart rate, and workout here. Fit Buddy clears the readings when you leave this view or disconnect. Oura data stays out of AI coaching and saved history.",
  },
] as const;

type WearableProvider = (typeof wearableProviders)[number]["provider"];
type IntegrationStatus = { user_id: number } & Record<WearableProvider, WearableProviderStatus>;

export default function ProfilePage() {
  const router = useRouter();
  const editorRef = useRef<HTMLFormElement | null>(null);
  const [userData, setUserData] = useState<UserData | null>(null);
  const [profile, setProfile] = useState<ProfileData | null>(null);
  const [streak, setStreak] = useState(0);
  const [form, setForm] = useState<FormState>({
    name: "",
    age: "",
    gender: "",
    height_cm: "",
    weight_kg: "",
    goal: "",
    activity_level: "",
    experience_level: "",
    diet_preference: "",
    injuries: "",
    workout_days: "",
  });
  const [passwordForm, setPasswordForm] = useState<PasswordFormState>({
    currentPassword: "",
    newPassword: "",
    confirmPassword: "",
  });
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [preferenceSaving, setPreferenceSaving] = useState(false);
  const [passwordSaving, setPasswordSaving] = useState(false);
  const [isEditing, setIsEditing] = useState(false);
  const [message, setMessage] = useState("");
  const [whoopFile, setWhoopFile] = useState<File | null>(null);
  const [whoopLoading, setWhoopLoading] = useState(false);
  const [exportLoading, setExportLoading] = useState(false);
  const [whoopAnalysis, setWhoopAnalysis] = useState<WhoopAnalysis | null>(null);
  const [integrationStatus, setIntegrationStatus] = useState<IntegrationStatus | null>(null);
  const [integrationLoading, setIntegrationLoading] = useState(false);
  const [ouraView, setOuraView] = useState<WearableProviderStatus | null>(null);
  const ouraRequest = useRef<AbortController | null>(null);

  useEffect(() => {
    function clearOuraView() {
      ouraRequest.current?.abort();
      setOuraView(null);
    }
    window.addEventListener("pagehide", clearOuraView);
    return () => {
      window.removeEventListener("pagehide", clearOuraView);
      ouraRequest.current?.abort();
    };
  }, []);

  async function refreshIntegrations(authToken = localStorage.getItem("token")) {
    if (!authToken) {
      return;
    }

    setIntegrationLoading(true);

    try {
      const response = await fetch(apiUrl("/integrations/status"), {
        headers: {
          Authorization: `Bearer ${authToken}`,
        },
      });

      if (response.ok) {
        setIntegrationStatus((await response.json()) as IntegrationStatus);
      }
    } catch (error) {
      console.error("Error loading integrations:", error);
    } finally {
      setIntegrationLoading(false);
    }
  }

  function showIntegrationRedirectMessage() {
    const params = new URLSearchParams(window.location.search);
    const integration = params.get("integration");
    const status = params.get("status");

    const selected = wearableProviders.find(({ provider }) => provider === integration);
    if (!selected || !status) {
      return;
    }

    const providerLabel = selected.name;

    if (status === "connected") {
      setMessage(`${providerLabel} connected successfully. You can sync your latest data now.`);
    } else if (params.get("reason") === "provider_denied") {
      setMessage(`${providerLabel} connection was canceled.`);
    } else if (params.get("reason") === `${integration}_not_configured`) {
      setMessage(`${providerLabel} is not configured on the backend yet.`);
    } else {
      setMessage(`${providerLabel} connection could not be completed. Please try again.`);
    }

    window.history.replaceState(null, "", window.location.pathname);
  }

  useEffect(() => {
    async function loadUserProfile() {
      const token = localStorage.getItem("token");

      if (!token) {
        router.push("/signin");
        return;
      }

      try {
        const meResponse = await fetch(
          apiUrl("/me"), { headers: { Authorization: `Bearer ${token}` } },
        );

        if (!meResponse.ok) {
          localStorage.removeItem("token");
          localStorage.removeItem("profile_id");
          router.push("/signin");
          return;
        }

        const meData = (await meResponse.json()) as UserData;
        setUserData(meData);
        localStorage.setItem("profile_id", String(meData.id));

        const reportResponse = await fetch(
          apiUrl(`/trainer-report/${meData.id}`),
        );

        if (!reportResponse.ok) {
          throw new Error("Failed to fetch trainer report");
        }

        const reportData = (await reportResponse.json()) as TrainerReport;
        const reportProfile = reportData.profile;

        setProfile(reportProfile);
        setStreak(reportData.progress_analytics?.current_streak ?? 0);
        setForm({
          name: reportProfile.name,
          age: String(reportProfile.age),
          gender: reportProfile.gender,
          height_cm: String(reportProfile.height_cm),
          weight_kg: String(reportProfile.weight_kg),
          goal: reportProfile.goal,
          activity_level: reportProfile.activity_level,
          experience_level: reportProfile.experience_level,
          diet_preference: reportProfile.diet_preference,
          injuries: reportProfile.injuries || "",
          workout_days: String(reportProfile.workout_days),
        });
        await refreshIntegrations(token);
        showIntegrationRedirectMessage();
      } catch (error) {
        console.error("Error loading profile:", error);
        router.push("/signin");
      } finally {
        setLoading(false);
      }
    }

    loadUserProfile();
  }, [router]);

  function handleChange(
    event: ChangeEvent<HTMLInputElement | HTMLSelectElement>,
  ) {
    setForm((current) => ({
      ...current,
      [event.target.name]: event.target.value,
    }));
  }

  function handlePasswordChange(event: ChangeEvent<HTMLInputElement>) {
    setPasswordForm((current) => ({
      ...current,
      [event.target.name]: event.target.value,
    }));
  }

  function scrollToEditor() {
    window.setTimeout(() => {
      editorRef.current?.scrollIntoView({
        behavior: "smooth",
        block: "start",
      });
    }, 0);
  }

  function openEditor() {
    setIsEditing(true);
    scrollToEditor();
  }

  async function handleSave(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();

    if (!userData) {
      return;
    }

    setSaving(true);
    setMessage("");

    try {
      const response = await fetch(
        apiUrl(`/profiles/${userData.id}`),
        {
          method: "PUT",
          headers: {
            "Content-Type": "application/json",
          },
          body: JSON.stringify({
            name: form.name,
            age: Number(form.age),
            gender: form.gender,
            height_cm: Number(form.height_cm),
            weight_kg: Number(form.weight_kg),
            goal: form.goal,
            activity_level: form.activity_level,
            experience_level: form.experience_level,
            diet_preference: form.diet_preference,
            injuries: form.injuries,
            workout_days: Number(form.workout_days),
          }),
        },
      );

      if (!response.ok) {
        throw new Error("Failed to update profile");
      }

      const updatedProfile = (await response.json()) as ProfileData;
      setProfile(updatedProfile);
      setForm({
        name: updatedProfile.name,
        age: String(updatedProfile.age),
        gender: updatedProfile.gender,
        height_cm: String(updatedProfile.height_cm),
        weight_kg: String(updatedProfile.weight_kg),
        goal: updatedProfile.goal,
        activity_level: updatedProfile.activity_level,
        experience_level: updatedProfile.experience_level,
        diet_preference: updatedProfile.diet_preference,
        injuries: updatedProfile.injuries || "",
        workout_days: String(updatedProfile.workout_days),
      });
      setIsEditing(false);
      setMessage("Profile updated successfully.");
      setTimeout(() => setMessage(""), 3000);
    } catch (error) {
      console.error("Error saving profile:", error);
      setMessage("Failed to update profile. Please try again.");
    } finally {
      setSaving(false);
    }
  }

  async function handleWorkoutDaysUpdate(workoutDays: string) {
    if (!userData || !profile) {
      return;
    }

    if (String(profile.workout_days) === workoutDays) {
      return;
    }

    setPreferenceSaving(true);
    setMessage("");

    try {
      const response = await fetch(apiUrl(`/profiles/${userData.id}`), {
        method: "PUT",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({
          workout_days: Number(workoutDays),
        }),
      });

      if (!response.ok) {
        throw new Error("Failed to update workout days");
      }

      const updatedProfile = (await response.json()) as ProfileData;
      setProfile(updatedProfile);
      setForm((current) => ({
        ...current,
        workout_days: String(updatedProfile.workout_days),
      }));
      setMessage("Workout days updated successfully.");
      setTimeout(() => setMessage(""), 3000);
    } catch (error) {
      console.error("Error updating workout days:", error);
      setMessage("Failed to update workout days. Please try again.");
    } finally {
      setPreferenceSaving(false);
    }
  }

  async function handleChangePassword(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();

    const token = localStorage.getItem("token");
    if (!token) {
      router.push("/signin");
      return;
    }

    if (passwordForm.newPassword.length < 8) {
      setMessage("New password must be at least 8 characters.");
      return;
    }

    if (passwordForm.newPassword !== passwordForm.confirmPassword) {
      setMessage("New password and confirmation do not match.");
      return;
    }

    setPasswordSaving(true);
    setMessage("");

    try {
      const response = await fetch(apiUrl("/auth/change-password"), {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Authorization: `Bearer ${token}`,
        },
        body: JSON.stringify({
          current_password: passwordForm.currentPassword,
          new_password: passwordForm.newPassword,
        }),
      });
      const data = await response.json();

      if (!response.ok) {
        throw new Error(data.detail || "Could not change password.");
      }

      setPasswordForm({
        currentPassword: "",
        newPassword: "",
        confirmPassword: "",
      });
      setMessage(data.message || "Password changed successfully.");
      setTimeout(() => setMessage(""), 3000);
    } catch (error) {
      console.error("Error changing password:", error);
      setMessage(
        error instanceof Error
          ? error.message
          : "Could not change password. Please try again.",
      );
    } finally {
      setPasswordSaving(false);
    }
  }

  async function handleWhoopAnalyze(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();

    if (!userData || !whoopFile) {
      setMessage("Choose your Whoop export file first.");
      return;
    }

    setWhoopLoading(true);
    setMessage("");

    try {
      const formData = new FormData();
      formData.append("profile_id", String(userData.id));
      formData.append("file", whoopFile);

      const response = await fetch(apiUrl("/whoop/analyze"), {
        method: "POST",
        body: formData,
      });
      const data = await response.json();

      if (!response.ok) {
        throw new Error(data.detail || "Failed to analyze Whoop export");
      }

      setWhoopAnalysis(data as WhoopAnalysis);
    } catch (error) {
      console.error("Error analyzing Whoop export:", error);
      setMessage(
        error instanceof Error
          ? error.message
          : "Failed to analyze Whoop export. Please try again.",
      );
    } finally {
      setWhoopLoading(false);
    }
  }

  async function handleDataExport() {
    const token = localStorage.getItem("token");

    if (!token) {
      router.push("/signin");
      return;
    }

    setExportLoading(true);
    setMessage("");

    try {
      const response = await fetch(apiUrl("/data-export"), {
        headers: {
          Authorization: `Bearer ${token}`,
        },
      });

      if (!response.ok) {
        const data = await response.json().catch(() => ({}));
        throw new Error(data.detail || "Could not export your data.");
      }

      const exportData = await response.json();
      const blob = new Blob([JSON.stringify(exportData, null, 2)], {
        type: "application/json",
      });
      const url = URL.createObjectURL(blob);
      const anchor = document.createElement("a");
      const dateStamp = new Date().toISOString().slice(0, 10);
      anchor.href = url;
      anchor.download = `fit-buddy-data-${dateStamp}.json`;
      document.body.appendChild(anchor);
      anchor.click();
      anchor.remove();
      URL.revokeObjectURL(url);
      setMessage("Your Fit Buddy data export is ready.");
      setTimeout(() => setMessage(""), 3000);
    } catch (error) {
      console.error("Error exporting data:", error);
      setMessage(
        error instanceof Error
          ? error.message
          : "Could not export your data. Please try again.",
      );
    } finally {
      setExportLoading(false);
    }
  }

  async function handleIntegrationConnect(provider: WearableProvider) {
    const token = localStorage.getItem("token");

    if (!token) {
      router.push("/signin");
      return;
    }

    setIntegrationLoading(true);
    setMessage("");
    try {
      const response = await fetch(apiUrl(`/integrations/${provider}/connect`), {
        method: "POST",
        headers: { Authorization: `Bearer ${token}` },
      });
      const data = await response.json();
      if (!response.ok || !data.authorization_url) {
        throw new Error(data.detail || "Could not start the connection.");
      }
      window.location.assign(data.authorization_url);
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "Could not start the connection.");
      setIntegrationLoading(false);
    }
  }

  async function handleIntegrationSync(provider: WearableProvider) {
    const token = localStorage.getItem("token");

    if (!token) {
      router.push("/signin");
      return;
    }

    setIntegrationLoading(true);
    setMessage("");
    const controller = new AbortController();
    if (provider === "oura") {
      setOuraView(null);
      ouraRequest.current = controller;
    }

    try {
      const response = await fetch(apiUrl(`/integrations/${provider}/sync`), {
        method: "POST",
        signal: controller.signal,
        cache: "no-store",
        headers: {
          Authorization: `Bearer ${token}`,
        },
      });
      const data = await response.json();

      if (!response.ok) {
        throw new Error(data.detail || `Could not sync ${providerLabel(provider)} data.`);
      }

      if (controller.signal.aborted) return;
      if (provider === "oura") {
        setOuraView({ ...data.status, configured: true });
      } else {
        await refreshIntegrations(token);
      }
      const missing = data.unavailable?.length
        ? ` Unavailable data: ${data.unavailable.join(", ").replaceAll("_", " ")}. Check Oura permissions and membership.`
        : "";
      setMessage(
        provider === "oura"
          ? `Oura Ring synced successfully. Your latest readings are shown below.${missing}`
          : `${providerLabel(provider)} synced successfully. ${data.daily_metrics_synced} daily records and ${data.workouts_synced} workouts.${missing}`,
      );
    } catch (error) {
      if (controller.signal.aborted) return;
      console.error(`Error syncing ${provider}:`, error);
      setMessage(
        error instanceof Error
          ? error.message
          : `Could not sync ${providerLabel(provider)} data.`,
      );
    } finally {
      setIntegrationLoading(false);
    }
  }

  async function handleIntegrationDisconnect(provider: WearableProvider) {
    const token = localStorage.getItem("token");

    if (!token) {
      router.push("/signin");
      return;
    }

    setIntegrationLoading(true);
    setMessage("");
    if (provider === "oura") setOuraView(null);

    try {
      const response = await fetch(apiUrl(`/integrations/${provider}`), {
        method: "DELETE",
        headers: {
          Authorization: `Bearer ${token}`,
        },
      });
      const data = await response.json();

      if (!response.ok) {
        throw new Error(data.detail || `Could not disconnect ${providerLabel(provider)}.`);
      }

      await refreshIntegrations(token);
      setMessage(data.revoked === false ? data.message : `${providerLabel(provider)} disconnected successfully.`);
    } catch (error) {
      console.error(`Error disconnecting ${provider}:`, error);
      setMessage(
        error instanceof Error
          ? error.message
          : `Could not disconnect ${providerLabel(provider)}.`,
      );
    } finally {
      setIntegrationLoading(false);
    }
  }

  function handleLogout() {
    localStorage.removeItem("token");
    localStorage.removeItem("profile_id");
    router.push("/");
  }

  if (loading) {
    return (
      <main className="flex min-h-screen items-center justify-center bg-[#0a0a0a] text-[#e5e2e1]">
        <div className="rounded-xl border border-white/10 bg-[#121212]/70 p-8 text-center shadow-2xl backdrop-blur-xl">
          <div className="mx-auto mb-5 h-12 w-12 animate-spin rounded-full border-4 border-[#caf300]/30 border-t-[#caf300]" />
          <p className="text-lg font-semibold">Loading your profile...</p>
        </div>
      </main>
    );
  }

  if (!userData || !profile) {
    return null;
  }

  const selectedWorkoutDays = Number(form.workout_days || profile.workout_days);

  return (
    <main className="min-h-screen bg-[#0a0a0a] text-[#e5e2e1]">
      <AppRail active="profile" onLogout={handleLogout} />

      <header className="fixed top-0 z-40 flex w-full items-center justify-between bg-[#0a0a0a]/70 px-4 py-6 backdrop-blur-xl md:left-28 md:w-[calc(100%-7rem)] md:px-8">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-white md:text-3xl">
            Good morning, {firstName(profile.name)}
          </h1>
        </div>

        <div className="flex items-center gap-5">
          <button className="rounded-full p-2 text-white transition hover:bg-white/10">
            <span className="material-symbols-outlined">notifications</span>
          </button>
          <ProfileAvatar name={profile.name} size="sm" />
        </div>
      </header>

      <section className="min-h-screen px-4 pb-28 pt-32 md:ml-28 md:px-8">
        <div className="mx-auto max-w-7xl">
          <section className="rounded-xl border border-white/10 bg-[#121212]/70 p-6 shadow-2xl backdrop-blur-xl transition hover:border-[#caf300]/30 md:p-12">
            <div className="flex flex-col items-center gap-8 md:flex-row">
              <div className="relative">
                <div className="absolute -inset-1 rounded-full bg-[#caf300] opacity-25 blur transition" />
                <ProfileAvatar name={profile.name} size="lg" />
              </div>

              <div className="flex-1 text-center md:text-left">
                <h2 className="text-5xl font-black tracking-tight text-white">
                  {profile.name}
                </h2>

                <div className="mt-6 flex flex-wrap justify-center gap-6 md:justify-start">
                  <HeroStat label="Goal" value={labelize(profile.goal)} accent />
                  <Divider />
                  <HeroStat label="Level" value={labelize(profile.experience_level)} />
                  <Divider />
                  <HeroStat label="Streak" value={`${streak || 0} days`} />
                </div>
              </div>

              <button
                type="button"
                onClick={() => {
                  if (isEditing) {
                    setIsEditing(false);
                    return;
                  }

                  openEditor();
                }}
                className="flex items-center gap-2 rounded-lg bg-white px-6 py-3 text-sm font-bold text-[#0a0a0a] transition hover:bg-[#f97316] hover:text-white"
              >
                <span className="material-symbols-outlined text-base">edit</span>
                {isEditing ? "Close editor" : "Edit profile"}
              </button>
            </div>
          </section>

          {message && (
            <div
              className={`mt-6 rounded-xl border p-4 text-sm ${
                message.includes("successfully")
                  ? "border-[#4edea3]/30 bg-[#4edea3]/10 text-[#bfffe4]"
                  : "border-red-400/30 bg-red-500/10 text-red-200"
              }`}
            >
              {message}
            </div>
          )}

          {isEditing && (
            <form
              ref={editorRef}
              onSubmit={handleSave}
              className="mt-6 rounded-xl border border-[#caf300]/20 bg-[#121212]/70 p-6 shadow-2xl backdrop-blur-xl"
            >
              <div className="grid gap-4 md:grid-cols-4">
                <ProfileInput
                  label="Name"
                  name="name"
                  value={form.name}
                  onChange={handleChange}
                />
                <ProfileInput
                  label="Age"
                  name="age"
                  value={form.age}
                  onChange={handleChange}
                  type="number"
                />
                <ProfileSelect
                  label="Gender"
                  name="gender"
                  value={form.gender}
                  onChange={handleChange}
                  options={[
                    ["male", "Male"],
                    ["female", "Female"],
                    ["other", "Other"],
                  ]}
                />
                <ProfileInput
                  label="Height (cm)"
                  name="height_cm"
                  value={form.height_cm}
                  onChange={handleChange}
                  type="number"
                />
                <ProfileInput
                  label="Weight (kg)"
                  name="weight_kg"
                  value={form.weight_kg}
                  onChange={handleChange}
                  type="number"
                />
                <ProfileSelect
                  label="Goal"
                  name="goal"
                  value={form.goal}
                  onChange={handleChange}
                  options={GOAL_OPTIONS}
                />
                <ProfileSelect
                  label="Activity"
                  name="activity_level"
                  value={form.activity_level}
                  onChange={handleChange}
                  options={LEVEL_OPTIONS}
                />
                <ProfileSelect
                  label="Experience"
                  name="experience_level"
                  value={form.experience_level}
                  onChange={handleChange}
                  options={LEVEL_OPTIONS}
                />
                <ProfileSelect
                  label="Diet"
                  name="diet_preference"
                  value={form.diet_preference}
                  onChange={handleChange}
                  options={DIET_OPTIONS}
                />
                <ProfileSelect
                  label="Workout days"
                  name="workout_days"
                  value={form.workout_days}
                  onChange={handleChange}
                  options={WORKOUT_DAY_OPTIONS}
                />
                <div className="md:col-span-2">
                  <ProfileInput
                    label="Allergies / Injuries"
                    name="injuries"
                    value={form.injuries}
                    onChange={handleChange}
                  />
                </div>
              </div>

              <button
                type="submit"
                disabled={saving}
                className="mt-5 w-full rounded-xl bg-[#caf300] px-6 py-4 text-lg font-black text-[#171e00] transition hover:bg-[#d7ff28] disabled:cursor-not-allowed disabled:opacity-60 md:w-auto"
              >
                {saving ? "Saving..." : "Save changes"}
              </button>
            </form>
          )}

          <div className="mt-6 grid grid-cols-1 gap-6 md:grid-cols-2 lg:grid-cols-3">
            <ProfileCard title="Personal Info" icon="edit" onEdit={openEditor}>
              <InfoRow icon="calendar_today" label="Age" value={`${profile.age} yrs`} />
              <InfoRow icon="height" label="Height" value={`${formatNumber(profile.height_cm)} cm`} />
              <InfoRow icon="monitor_weight" label="Weight" value={`${formatNumber(profile.weight_kg)} kg`} />
              <InfoRow icon="person" label="Gender" value={labelize(profile.gender)} />
            </ProfileCard>

            <ProfileCard title="Fitness Goal" icon="edit" onEdit={openEditor}>
              <PillRow label="Primary Goal" value={labelize(profile.goal)} tone="primary" />
              <PillRow label="Target Weight" value={`${targetWeight(profile)} kg`} tone="outline" />
              <PillRow label="Activity Level" value={labelize(profile.activity_level)} tone="orange" />
              <PillRow label="Experience" value={labelize(profile.experience_level)} tone="secondary" />
            </ProfileCard>

            <ProfileCard title="Preferences" icon="settings" onEdit={openEditor}>
              <div>
                <p className="mb-3 text-xs font-bold uppercase tracking-wide text-[#c5c9ac]">
                  Workout Days
                </p>
                <div className="flex flex-wrap gap-2">
                  {["M", "T", "W", "T", "F", "S", "S"].map((day, index) => (
                    <span
                      key={`${day}-${index}`}
                      className={`rounded-lg px-3 py-1 text-xs font-bold ${
                        index < selectedWorkoutDays
                          ? "bg-[#caf300] text-[#171e00]"
                          : "bg-[#353534] text-white"
                      }`}
                    >
                      {day}
                    </span>
                  ))}
                </div>
                <div className="mt-4 grid grid-cols-2 gap-2 sm:grid-cols-4">
                  {WORKOUT_DAY_OPTIONS.map(([value, label]) => (
                    <button
                      key={value}
                      type="button"
                      onClick={() => handleWorkoutDaysUpdate(value)}
                      disabled={preferenceSaving}
                      className={`rounded-lg border px-3 py-2 text-xs font-black transition disabled:cursor-not-allowed disabled:opacity-60 ${
                        form.workout_days === value
                          ? "border-[#caf300] bg-[#caf300] text-[#171e00]"
                          : "border-white/10 bg-white/5 text-[#c5c9ac] hover:border-[#f97316]/50 hover:text-white"
                      }`}
                    >
                      {label}
                    </button>
                  ))}
                </div>
              </div>
              <PlainRow label="Dietary Path" value={labelize(profile.diet_preference)} />
              <PlainRow label="Allergies/Injuries" value={profile.injuries || "None"} />
            </ProfileCard>

            <ProfileCard title="Account Security" className="lg:col-span-3">
              <div className="grid gap-5 lg:grid-cols-[minmax(0,1fr)_minmax(0,2fr)]">
                <div className="grid gap-3">
                  <AccountRow label="Email" value={userData.email} />
                  <div className="rounded-lg border border-[#444932] bg-[#1c1b1b] p-4">
                    <p className="text-xs font-bold text-[#c5c9ac]">Password</p>
                    <p className="mt-1 text-white">••••••••••••</p>
                    <Link
                      href="/forgot-password"
                      className="mt-3 inline-flex text-sm font-bold text-[#f97316] transition hover:text-white"
                    >
                      Forgot password?
                    </Link>
                  </div>
                </div>

                <form
                  onSubmit={handleChangePassword}
                  className="rounded-xl border border-white/10 bg-[#0f0f0f] p-5"
                >
                  <div className="flex flex-wrap items-start justify-between gap-3">
                    <div>
                      <h4 className="text-xl font-black text-white">
                        Change password
                      </h4>
                      <p className="mt-2 text-sm leading-6 text-[#c5c9ac]">
                        Enter your current password and choose a new one with at
                        least 8 characters.
                      </p>
                    </div>
                    <span className="material-symbols-outlined text-[#f97316]">
                      lock_reset
                    </span>
                  </div>

                  <div className="mt-5 grid gap-4 md:grid-cols-3">
                    <ProfileInput
                      label="Current password"
                      name="currentPassword"
                      value={passwordForm.currentPassword}
                      onChange={handlePasswordChange}
                      type="password"
                    />
                    <ProfileInput
                      label="New password"
                      name="newPassword"
                      value={passwordForm.newPassword}
                      onChange={handlePasswordChange}
                      type="password"
                    />
                    <ProfileInput
                      label="Confirm new password"
                      name="confirmPassword"
                      value={passwordForm.confirmPassword}
                      onChange={handlePasswordChange}
                      type="password"
                    />
                  </div>

                  <button
                    type="submit"
                    disabled={
                      passwordSaving ||
                      passwordForm.newPassword.length < 8 ||
                      passwordForm.newPassword !== passwordForm.confirmPassword
                    }
                    className="mt-5 rounded-xl bg-[#f97316] px-5 py-3 text-sm font-black text-white transition hover:bg-[#fb923c] disabled:cursor-not-allowed disabled:opacity-60"
                  >
                    {passwordSaving ? "Updating..." : "Update password"}
                  </button>
                </form>
              </div>
            </ProfileCard>

            <ProfileCard title="Data Export" className="lg:col-span-3">
              <div className="grid gap-5 lg:grid-cols-[1fr_auto] lg:items-center">
                <div>
                  <p className="text-lg font-black text-white">
                    Download your Fit Buddy data
                  </p>
                  <p className="mt-2 max-w-3xl text-sm leading-6 text-[#c5c9ac]">
                    Export your profile, plans, check-ins, logged workouts,
                    nutrition logs, readiness scores, and synced wearable
                    metrics as a JSON file. Password hashes and OAuth tokens are
                    never included.
                  </p>
                </div>
                <button
                  type="button"
                  onClick={handleDataExport}
                  disabled={exportLoading}
                  className="inline-flex items-center justify-center gap-3 rounded-xl border border-[#f97316]/40 bg-[#f97316]/10 px-6 py-4 text-sm font-black text-[#ffad6f] transition hover:border-[#f97316] hover:bg-[#f97316] hover:text-white disabled:cursor-not-allowed disabled:opacity-60"
                >
                  <span className="material-symbols-outlined">download</span>
                  {exportLoading ? "Preparing..." : "Export data"}
                </button>
              </div>
            </ProfileCard>

            <ProfileCard title="Wearable Integrations" className="lg:col-span-3">
              {wearableProviders.map(({ provider, name, description }) => {
                const status = provider === "oura" && ouraView
                  ? ouraView
                  : integrationStatus?.[provider];
                return (
                  <WearableIntegrationPanel
                    key={provider}
                    provider={provider}
                    name={name}
                    description={description}
                    status={status}
                    connected={Boolean(status?.connected)}
                    configured={Boolean(status?.configured)}
                    loading={integrationLoading}
                    onConnect={() => handleIntegrationConnect(provider)}
                    onSync={() => handleIntegrationSync(provider)}
                    onDisconnect={() => handleIntegrationDisconnect(provider)}
                  />
                );
              })}
            </ProfileCard>

            <ProfileCard title="Whoop Export Score" className="lg:col-span-3">
              <div className="rounded-xl border border-[#f97316]/20 bg-[#f97316]/5 p-5">
                <p className="text-sm font-semibold uppercase tracking-wide text-[#ffad6f]">
                  Import recovery data
                </p>
                <p className="mt-2 max-w-3xl text-sm leading-6 text-[#c5c9ac]">
                  Upload your Whoop export as CSV, JSON, or ZIP. Fit Buddy will
                  compare recovery signals with your checked workouts and logged
                  meals from the last 30 days.
                </p>
              </div>

              <form
                onSubmit={handleWhoopAnalyze}
                className="grid gap-3 md:grid-cols-[1fr_auto]"
              >
                <input
                  type="file"
                  accept=".csv,.json,.zip,text/csv,application/json,application/zip"
                  onChange={(event) => {
                    setWhoopFile(event.target.files?.[0] ?? null);
                  }}
                  className="w-full rounded-xl border border-white/10 bg-[#1c1b1b] px-4 py-3 text-sm text-white file:mr-4 file:rounded-lg file:border-0 file:bg-[#f97316] file:px-4 file:py-2 file:text-sm file:font-bold file:text-white hover:border-[#f97316]/40"
                />
                <button
                  type="submit"
                  disabled={whoopLoading || !whoopFile}
                  className="rounded-xl bg-[#f97316] px-6 py-3 text-sm font-black text-white transition hover:bg-[#fb923c] disabled:cursor-not-allowed disabled:opacity-60"
                >
                  {whoopLoading ? "Analyzing..." : "Analyze export"}
                </button>
              </form>

              {whoopAnalysis && (
                <div className="grid gap-4">
                  <div className="grid gap-3 md:grid-cols-4">
                    <ScoreTile
                      label="Overall score"
                      value={`${whoopAnalysis.overall_score}/100`}
                      accent
                    />
                    <ScoreTile
                      label="Recovery"
                      value={formatOptional(whoopAnalysis.whoop.recovery_score, "%")}
                    />
                    <ScoreTile
                      label="Sleep"
                      value={formatOptional(whoopAnalysis.whoop.sleep_score, "%")}
                    />
                    <ScoreTile
                      label="Strain"
                      value={formatOptional(whoopAnalysis.whoop.strain_score, "%")}
                    />
                  </div>

                  <div className="grid gap-4 lg:grid-cols-2">
                    <div className="rounded-xl border border-white/10 bg-[#1c1b1b] p-5">
                      <h4 className="text-lg font-black text-white">
                        Fit Buddy consistency
                      </h4>
                      <div className="mt-4 grid gap-3">
                        <PlainRow
                          label="Workout consistency"
                          value={`${whoopAnalysis.fit_buddy.workout_consistency}%`}
                        />
                        <PlainRow
                          label="Diet consistency"
                          value={`${whoopAnalysis.fit_buddy.diet_consistency}%`}
                        />
                        <PlainRow
                          label="Workout days"
                          value={`${whoopAnalysis.fit_buddy.completed_workout_days}/${whoopAnalysis.fit_buddy.target_workout_days}`}
                        />
                        <PlainRow
                          label="Logged diet days"
                          value={`${whoopAnalysis.fit_buddy.logged_diet_days}/30`}
                        />
                      </div>
                    </div>

                    <div className="rounded-xl border border-white/10 bg-[#1c1b1b] p-5">
                      <h4 className="text-lg font-black text-white">
                        Coach notes
                      </h4>
                      <p className="mt-3 text-sm leading-6 text-[#c5c9ac]">
                        {whoopAnalysis.summary}
                      </p>
                      <ul className="mt-4 grid gap-2 text-sm text-white">
                        {whoopAnalysis.recommendations.map((item) => (
                          <li key={item} className="flex gap-2">
                            <span className="text-[#f97316]">-</span>
                            <span>{item}</span>
                          </li>
                        ))}
                      </ul>
                    </div>
                  </div>

                  <p className="text-xs text-[#c5c9ac]">
                    Analyzed {whoopAnalysis.source.rows_analyzed} rows from{" "}
                    {whoopAnalysis.source.filename}.
                  </p>
                </div>
              )}
            </ProfileCard>
          </div>

          <div className="mt-6 flex justify-center">
            <button
              type="button"
              onClick={handleLogout}
              className="flex w-full max-w-md items-center justify-center gap-4 rounded-xl border-2 border-red-500 px-6 py-5 text-2xl font-bold text-red-500 transition hover:bg-red-500 hover:text-white"
            >
              <span className="material-symbols-outlined">logout</span>
              Log out
            </button>
          </div>
        </div>
      </section>
    </main>
  );
}

function ProfileAvatar({
  name,
  size,
}: {
  name: string;
  size: "sm" | "lg";
}) {
  const sizeClass =
    size === "lg"
      ? "h-32 w-32 text-5xl md:h-40 md:w-40"
      : "h-10 w-10 text-base";

  return (
    <div
      className={`${sizeClass} relative flex shrink-0 items-center justify-center overflow-hidden rounded-full border-2 border-[#caf300] bg-[radial-gradient(circle_at_35%_25%,#3a3939,#0e0e0e_70%)] font-black text-[#caf300] shadow-[0_0_35px_rgba(202,243,0,0.18)]`}
    >
      {initials(name)}
    </div>
  );
}

function HeroStat({
  label,
  value,
  accent = false,
}: {
  label: string;
  value: string;
  accent?: boolean;
}) {
  return (
    <div className="flex flex-col">
      <span className="text-xs font-bold uppercase tracking-wide text-[#c5c9ac]">
        {label}
      </span>
      <span className={`text-2xl font-bold ${accent ? "text-[#caf300]" : "text-white"}`}>
        {value}
      </span>
    </div>
  );
}

function Divider() {
  return <div className="hidden h-12 w-px bg-[#444932] md:block" />;
}

function ProfileCard({
  title,
  icon,
  className = "",
  onEdit,
  children,
}: {
  title: string;
  icon?: string;
  className?: string;
  onEdit?: () => void;
  children: React.ReactNode;
}) {
  return (
    <section
      className={`rounded-xl border border-white/10 bg-[#121212]/70 p-6 shadow-2xl backdrop-blur-xl transition hover:border-[#caf300]/30 ${className}`}
    >
      <div className="mb-6 flex items-center justify-between border-b border-[#444932] pb-3">
        <h3 className="text-2xl font-bold text-white">{title}</h3>
        {icon && onEdit && (
          <button
            type="button"
            onClick={onEdit}
            className="flex h-10 w-10 items-center justify-center rounded-full text-[#f97316] transition hover:bg-[#f97316]/10 hover:text-[#ffad6f]"
            aria-label={`Edit ${title}`}
          >
            <span className="material-symbols-outlined">{icon}</span>
          </button>
        )}
      </div>
      <div className="flex flex-col gap-5">{children}</div>
    </section>
  );
}

function WearableIntegrationPanel({
  provider,
  name,
  description,
  status,
  connected,
  configured,
  loading,
  onConnect,
  onSync,
  onDisconnect,
}: {
  provider: WearableProvider;
  name: string;
  description: string;
  status: WearableProviderStatus | undefined;
  connected: boolean;
  configured: boolean;
  loading: boolean;
  onConnect: () => void;
  onSync: () => void;
  onDisconnect: () => void;
}) {
  const latestMetrics = status?.latest_metrics;
  const latestSleep = status?.latest_sleep ?? latestMetrics;
  const latestWorkout = status?.latest_workout;
  const metrics = [
    ["Last synced", formatDateTime(status?.last_synced_at)],
    ["Sleep", formatSleepMinutes(latestSleep?.sleep_minutes)],
  ];
  if (provider === "whoop") {
    metrics.push(
      ["Recovery", formatOptional(latestMetrics?.recovery_score, "%")],
      ["Strain", formatOptional(latestMetrics?.strain)],
    );
  } else {
    metrics.push(
      ["Steps", formatOptional(latestMetrics?.steps)],
      ["Active", formatOptional(latestMetrics?.active_minutes, " min")],
    );
  }
  if (provider === "oura") {
    metrics.push(
      ["Oura Readiness", formatOptional(latestMetrics?.oura_readiness_score ?? latestSleep?.oura_readiness_score, "/100")],
      ["Sleep score", formatOptional(latestSleep?.sleep_score, "/100")],
      ["Avg HR (UTC)", formatOptional(latestMetrics?.average_hr, " bpm")],
      ["Lowest sleep HR", formatOptional(latestSleep?.lowest_sleep_hr, " bpm")],
      ["Sleep HRV", formatOptional(latestSleep?.hrv, " ms")],
      ["Total calories", formatOptional(latestMetrics?.calories_burned, " kcal")],
    );
  }

  return (
    <div className="rounded-xl border border-white/10 bg-[#0f0f0f] p-5">
      <div className="grid gap-4 lg:grid-cols-[1fr_auto] lg:items-center">
        <div>
          <div className="flex flex-wrap items-center gap-3">
            <span className="material-symbols-outlined text-[#f97316]">
              {provider === "fitbit" ? "directions_run" : "monitor_heart"}
            </span>
            <h4 className="text-2xl font-black text-white">{name}</h4>
            <span
              className={`rounded-full px-3 py-1 text-xs font-black ${
                connected
                  ? "bg-[#4edea3]/15 text-[#8ff8c8]"
                  : "bg-white/10 text-[#c5c9ac]"
              }`}
            >
              {connected ? "Connected" : "Not connected"}
            </span>
          </div>
          <p className="mt-3 max-w-3xl text-sm leading-6 text-[#c5c9ac]">
            {description}
            {provider === "oura"
              ? " Disconnect to stop access and request revocation at Oura."
              : " Synced data feeds dashboard insights, readiness scoring, and AI Trainer context."}
          </p>
          {!configured && (
            <p className="mt-3 rounded-lg border border-[#f97316]/30 bg-[#f97316]/10 px-4 py-3 text-sm text-[#ffcfad]">
              {name} credentials are not configured on the backend yet.
            </p>
          )}
        </div>

        <div className="grid gap-3 sm:grid-cols-3 lg:min-w-[420px]">
          {!connected ? (
            <button
              type="button"
              onClick={onConnect}
              disabled={!configured || loading}
              className="rounded-xl bg-[#f97316] px-5 py-3 text-sm font-black text-white transition hover:bg-[#fb923c] disabled:cursor-not-allowed disabled:opacity-50 sm:col-span-3"
            >
              Connect {name}
            </button>
          ) : (
            <>
              <button
                type="button"
                onClick={onSync}
                disabled={!configured || loading}
                className="rounded-xl bg-[#f97316] px-5 py-3 text-sm font-black text-white transition hover:bg-[#fb923c] disabled:cursor-not-allowed disabled:opacity-50 sm:col-span-2"
              >
                {loading ? "Syncing..." : "Sync Now"}
              </button>
              <button
                type="button"
                onClick={onDisconnect}
                disabled={loading}
                className="rounded-xl border border-red-500/60 px-5 py-3 text-sm font-black text-red-300 transition hover:bg-red-500 hover:text-white disabled:cursor-not-allowed disabled:opacity-50"
              >
                Disconnect
              </button>
            </>
          )}
        </div>
      </div>

      {(provider !== "oura" || status?.last_synced_at) && (
        <div className="mt-5 grid gap-3 md:grid-cols-4">
          {metrics.map(([label, value]) => (
            <ScoreTile key={label} label={label} value={value} />
          ))}
        </div>
      )}

      {latestWorkout && (
        <div className="mt-5 rounded-xl border border-white/10 bg-[#1c1b1b] p-5">
          <p className="text-xs font-bold uppercase tracking-wide text-[#c5c9ac]">
            Latest detected workout
          </p>
          <div className="mt-3 grid gap-3 md:grid-cols-4">
            <PlainRow
              label="Type"
              value={latestWorkout.workout_type || "Workout"}
            />
            <PlainRow
              label="Duration"
              value={formatOptional(latestWorkout.duration_minutes, " min")}
            />
            <PlainRow
              label="Calories"
              value={formatOptional(latestWorkout.calories, " kcal")}
            />
            {provider !== "oura" && (
              <PlainRow
                label="Avg HR"
                value={formatOptional(latestWorkout.avg_hr, " bpm")}
              />
            )}
          </div>
        </div>
      )}
    </div>
  );
}

function ScoreTile({
  label,
  value,
  accent = false,
}: {
  label: string;
  value: string;
  accent?: boolean;
}) {
  return (
    <div className="rounded-xl border border-white/10 bg-[#0f0f0f] p-4">
      <p className="text-xs font-bold uppercase tracking-wide text-[#c5c9ac]">
        {label}
      </p>
      <p
        className={`mt-2 text-3xl font-black ${
          accent ? "text-[#f97316]" : "text-white"
        }`}
      >
        {value}
      </p>
    </div>
  );
}

function InfoRow({
  icon,
  label,
  value,
}: {
  icon: string;
  label: string;
  value: string;
}) {
  return (
    <div className="flex items-center justify-between gap-4">
      <div className="flex items-center gap-3 text-[#c5c9ac]">
        <span className="material-symbols-outlined">{icon}</span>
        <span>{label}</span>
      </div>
      <span className="text-lg font-bold text-white">{value}</span>
    </div>
  );
}

function PillRow({
  label,
  value,
  tone,
}: {
  label: string;
  value: string;
  tone: "primary" | "outline" | "orange" | "secondary";
}) {
  const toneClass = {
    primary: "bg-[#caf300] text-[#171e00]",
    outline: "border border-[#caf300]/30 text-[#caf300]",
    orange: "bg-orange-500/20 text-orange-300",
    secondary: "bg-[#00a572] text-[#00311f]",
  }[tone];

  return (
    <div className="flex items-center justify-between gap-4">
      <span className="text-[#c5c9ac]">{label}</span>
      <span className={`rounded-full px-3 py-1 text-xs font-bold ${toneClass}`}>
        {value}
      </span>
    </div>
  );
}

function PlainRow({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex items-center justify-between gap-4">
      <span className="text-[#c5c9ac]">{label}</span>
      <span className="font-bold text-white">{value}</span>
    </div>
  );
}

function AccountRow({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex cursor-pointer items-center justify-between gap-4 rounded-lg border border-[#444932] bg-[#1c1b1b] p-4 transition hover:border-[#f97316]">
      <div className="min-w-0">
        <p className="text-xs font-bold text-[#c5c9ac]">{label}</p>
        <p className="mt-1 truncate text-white">{value}</p>
      </div>
      <span className="material-symbols-outlined text-[#c5c9ac]">chevron_right</span>
    </div>
  );
}

function ProfileInput({
  label,
  name,
  value,
  onChange,
  type = "text",
}: {
  label: string;
  name: string;
  value: string;
  onChange: (event: ChangeEvent<HTMLInputElement>) => void;
  type?: string;
}) {
  return (
    <label className="block">
      <span className="mb-2 block text-xs font-bold uppercase tracking-wide text-[#c5c9ac]">
        {label}
      </span>
      <input
        name={name}
        value={value}
        onChange={onChange}
        type={type}
        className="w-full rounded-xl border border-white/10 bg-[#1c1b1b] px-4 py-3 text-white outline-none transition hover:border-[#f97316]/40 focus:border-[#f97316]"
      />
    </label>
  );
}

function ProfileSelect({
  label,
  name,
  value,
  onChange,
  options,
}: {
  label: string;
  name: string;
  value: string;
  onChange: (event: ChangeEvent<HTMLSelectElement>) => void;
  options: ReadonlyArray<ReadonlyArray<string>>;
}) {
  return (
    <label className="block">
      <span className="mb-2 block text-xs font-bold uppercase tracking-wide text-[#c5c9ac]">
        {label}
      </span>
      <select
        name={name}
        value={value}
        onChange={onChange}
        className="w-full rounded-xl border border-white/10 bg-[#1c1b1b] px-4 py-3 text-white outline-none transition hover:border-[#f97316]/40 focus:border-[#f97316]"
      >
        {options.map(([optionValue, optionLabel]) => (
          <option key={optionValue} value={optionValue}>
            {optionLabel}
          </option>
        ))}
      </select>
    </label>
  );
}

function firstName(name: string) {
  return name.trim().split(" ")[0] || "Athlete";
}

function initials(name: string) {
  const parts = name.trim().split(/\s+/).filter(Boolean);
  return parts
    .slice(0, 2)
    .map((part) => part[0]?.toUpperCase())
    .join("") || "V";
}

function labelize(value: string) {
  return labelizeProfileValue(value);
}

function formatNumber(value: number) {
  return Number.isInteger(value) ? String(value) : value.toFixed(1);
}

function formatOptional(value: number | null | undefined, suffix = "") {
  if (typeof value !== "number" || Number.isNaN(value)) {
    return "Not found";
  }

  return `${formatNumber(value)}${suffix}`;
}

function formatSleepMinutes(value: number | null | undefined) {
  if (typeof value !== "number" || Number.isNaN(value)) {
    return "Not found";
  }

  const hours = Math.floor(value / 60);
  const minutes = Math.round(value % 60);
  return `${hours}h ${minutes}m`;
}

function formatDateTime(value: string | null | undefined) {
  if (!value) {
    return "Not synced";
  }

  const date = new Date(value);
  if (Number.isNaN(date.getTime())) {
    return "Not synced";
  }

  return date.toLocaleDateString(undefined, {
    month: "short",
    day: "numeric",
    hour: "numeric",
    minute: "2-digit",
  });
}

function providerLabel(provider: WearableProvider) {
  return wearableProviders.find((item) => item.provider === provider)?.name ?? provider;
}

function targetWeight(profile: ProfileData) {
  return formatNumber(targetWeightForGoal(profile.goal, profile.weight_kg));
}


