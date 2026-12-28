"use client";

import { apiUrl } from "@/lib/api";
import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import Input from "@/components/Input";
import Select from "@/components/Select";
import FitBuddyLogo from "@/components/FitBuddyLogo";
import {
  DIET_OPTIONS,
  GOAL_OPTIONS,
  LEVEL_OPTIONS,
  WORKOUT_DAY_OPTIONS,
} from "@/lib/profileOptions";

export default function SignupPage() {
  const router = useRouter();
  const [form, setForm] = useState({
    name: "",
    email: "",
    password: "",
    age: "",
    gender: "male",
    height_cm: "",
    weight_kg: "",
    goal: "Lose Weight",
    activity_level: "Intermediate",
    diet_preference: "non_veg",
    experience_level: "Intermediate",
    workout_days: "3",
    injuries: "",
  });
  const [message, setMessage] = useState("");
  const [oauthToken, setOauthToken] = useState("");
  const [isGoogleLoading, setIsGoogleLoading] = useState(false);

  useEffect(() => {
    const token = new URLSearchParams(window.location.search).get("oauth_token");
    if (!token) return;

    setOauthToken(token);

    async function loadOAuthProfile() {
      try {
        const response = await fetch(apiUrl(`/oauth/registration/${token}`));
        const data = await response.json();

        if (!response.ok) {
          setMessage("Google signup link expired. Please start again.");
          return;
        }

        setForm((current) => ({
          ...current,
          name: data.name || current.name,
          email: data.email || current.email,
          password: "",
        }));
        setMessage("Google verified. Complete your fitness details to create your profile.");
      } catch (error) {
        console.error("OAuth signup load error:", error);
        setMessage("Could not load your Google signup details.");
      }
    }

    loadOAuthProfile();
  }, []);

  function handleChange(
    e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement>
  ) {
    setForm({
      ...form,
      [e.target.name]: e.target.value,
    });
  }

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();

    const payload = {
      ...form,
      oauth_token: oauthToken || undefined,
      password: oauthToken ? undefined : form.password,
      age: Number(form.age),
      height_cm: Number(form.height_cm),
      weight_kg: Number(form.weight_kg),
      workout_days: Number(form.workout_days),
    };

    const response = await fetch(apiUrl("/profiles"), {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify(payload),
    });

    const data = await response.json();

    if (response.ok) {
      if (oauthToken) {
        router.push("/signin");
      } else {
        const loginResponse = await fetch(apiUrl("/login"), {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
          },
          body: JSON.stringify({
            email: form.email,
            password: form.password,
          }),
        });
        const loginData = await loginResponse.json();

        if (!loginResponse.ok) {
          router.push("/signin");
          return;
        }

        localStorage.setItem("token", loginData.access_token);
        localStorage.setItem("profile_id", String(data.id));
        router.push("/dashboard");
      }
    } else {
      setMessage(data.detail || "Signup failed. Please check your details and try again.");
    }
  }

  async function handleGoogleSignup() {
    setMessage("");
    setIsGoogleLoading(true);

    try {
      const response = await fetch(apiUrl("/oauth/google/start"));
      const data = await response.json();

      if (!response.ok) {
        setMessage(data.detail || "Google signup is not configured yet.");
        return;
      }

      window.location.href = data.authorization_url;
    } catch (error) {
      console.error("Google signup error:", error);
      setMessage("Could not start Google signup.");
    } finally {
      setIsGoogleLoading(false);
    }
  }

  return (
    <main className="min-h-screen bg-[#0a0a0a] text-white">
      <section className="mx-auto flex min-h-screen max-w-7xl flex-col justify-center px-6 py-10">
        <div className="mb-8 rounded-2xl border border-white/10 bg-[#121212]/80 p-8 shadow-2xl backdrop-blur-xl">
          <FitBuddyLogo variant="wordmark" className="mb-6 h-12 w-auto" />
          <p className="text-xs font-black uppercase tracking-[0.32em] text-[#f97316]">
            Build your profile
          </p>
          <h1 className="mt-2 text-4xl font-black uppercase tracking-tight text-white">
            Create Your Fitness Profile
          </h1>
          <p className="mt-3 max-w-2xl text-[#c5c9ac]">
            Sign up to get a personalized workout and diet plan tailored to your
            goals.
          </p>
        </div>

        <form
          onSubmit={handleSubmit}
          className="rounded-2xl border border-white/10 bg-[#121212]/80 p-8 shadow-2xl backdrop-blur-xl"
        >
          <div className="grid grid-cols-1 gap-5 md:grid-cols-2">
            <Input
              label="Name"
              name="name"
              value={form.name}
              onChange={handleChange}
            />
            <Input
              label="Email"
              name="email"
              value={form.email}
              onChange={handleChange}
              type="email"
            />
            {!oauthToken && (
              <Input
                label="Password"
                name="password"
                value={form.password}
                onChange={handleChange}
                type="password"
              />
            )}
            <Input
              label="Age"
              name="age"
              value={form.age}
              onChange={handleChange}
              type="number"
            />
            <Input
              label="Height (cm)"
              name="height_cm"
              value={form.height_cm}
              onChange={handleChange}
              type="number"
            />
            <Input
              label="Weight (kg)"
              name="weight_kg"
              value={form.weight_kg}
              onChange={handleChange}
              type="number"
            />

            <Select
              label="Workout Days / Week"
              name="workout_days"
              value={form.workout_days}
              onChange={handleChange}
              options={[
                ...WORKOUT_DAY_OPTIONS,
              ]}
            />

            <Select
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

            <Select
              label="Goal"
              name="goal"
              value={form.goal}
              onChange={handleChange}
              options={[...GOAL_OPTIONS]}
            />

            <Select
              label="Activity Level"
              name="activity_level"
              value={form.activity_level}
              onChange={handleChange}
              options={[...LEVEL_OPTIONS]}
            />

            <Select
              label="Diet Preference"
              name="diet_preference"
              value={form.diet_preference}
              onChange={handleChange}
              options={[...DIET_OPTIONS]}
            />

            <Select
              label="Experience Level"
              name="experience_level"
              value={form.experience_level}
              onChange={handleChange}
              options={[...LEVEL_OPTIONS]}
            />

            <Input
              label="Injuries"
              name="injuries"
              value={form.injuries}
              onChange={handleChange}
            />
          </div>

          <button
            type="submit"
            className="mt-8 w-full rounded-xl bg-[#caf300] px-6 py-4 text-lg font-black text-[#171e00] transition hover:bg-[#f97316] hover:text-white focus:outline-none focus:ring-2 focus:ring-[#f97316]/60"
          >
            {oauthToken ? "Create Verified Profile" : "Sign Up"}
          </button>

          {!oauthToken && (
            <button
              type="button"
              onClick={handleGoogleSignup}
              disabled={isGoogleLoading}
              className="mt-4 w-full rounded-xl border border-white/10 bg-white/5 px-6 py-4 text-base font-black text-white transition hover:border-[#f97316]/50 hover:bg-[#f97316]/10 disabled:cursor-not-allowed disabled:opacity-60"
            >
              {isGoogleLoading ? "Connecting..." : "Continue with Google"}
            </button>
          )}

          {message && (
            <div className="mt-6 rounded-2xl border border-rose-500/20 bg-rose-500/10 p-5 text-rose-100">
              {message}
            </div>
          )}

          <p className="mt-6 text-center text-sm leading-6 text-[#c5c9ac]">
            By signing up, you agree to the{" "}
            <Link href="/terms" className="font-semibold underline hover:text-white">
              Terms of Service
            </Link>
            . Review the{" "}
            <Link href="/privacy" className="font-semibold underline hover:text-white">
              Privacy Policy
            </Link>
            {" "}to learn how Fit Buddy handles your data.
          </p>

          <p className="mt-6 text-center text-sm text-[#c5c9ac]">
            Already have an account?{" "}
            <Link href="/signin" className="font-black text-[#f97316] transition hover:text-white">
              Sign in
            </Link>
          </p>
        </form>
      </section>
    </main>
  );
}


