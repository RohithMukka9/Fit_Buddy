"use client";

import { API_BASE_URL, apiUrl } from "@/lib/api";
import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import Input from "@/components/Input";
import FitBuddyLogo from "@/components/FitBuddyLogo";

export default function SignInPage() {
  const router = useRouter();

  const [form, setForm] = useState({
    email: "",
    password: "",
  });

  const [message, setMessage] = useState("");
  const [needsVerification, setNeedsVerification] = useState(false);
  const [isGoogleLoading, setIsGoogleLoading] = useState(false);

  useEffect(() => {
    const params = new URLSearchParams(window.location.search);
    const authError = params.get("auth_error");
    const reset = params.get("reset");

    if (reset === "success") {
      setMessage("Password reset successfully. You can sign in now.");
      return;
    }

    if (authError) {
      setMessage("Google sign in could not be completed. Please try again.");
    }
  }, []);

  function handleChange(e: React.ChangeEvent<HTMLInputElement>) {
    setForm({
      ...form,
      [e.target.name]: e.target.value,
    });
    setNeedsVerification(false);
  }

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();

    setMessage("");

    try {
      const loginResponse = await fetch(apiUrl("/login"), {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify(form),
      });

      const loginData = await loginResponse.json();

      if (!loginResponse.ok) {
        if (loginResponse.status === 403) {
          setNeedsVerification(true);
          setMessage("Please verify your email before signing in.");
        } else {
          setMessage(loginData.detail || "Invalid email or password.");
        }
        return;
      }

      localStorage.setItem("token", loginData.access_token);

      const meResponse = await fetch(
        `${API_BASE_URL}/me?token=${loginData.access_token}`
      );

      if (!meResponse.ok) {
        setMessage("Could not load your profile. Please try again.");
        return;
      }

      const meData = await meResponse.json();

      localStorage.setItem("profile_id", String(meData.id));

      router.push("/dashboard");
    } catch (error) {
      console.error("Sign in error:", error);
      setMessage("Could not reach the backend. Make sure FastAPI is running on port 8000.");
    }
  }

  async function handleGoogleSignIn() {
    setMessage("");
    setIsGoogleLoading(true);

    try {
      const response = await fetch(apiUrl("/oauth/google/start"));
      const data = await response.json();

      if (!response.ok) {
        setMessage(data.detail || "Google sign in is not configured yet.");
        return;
      }

      window.location.href = data.authorization_url;
    } catch (error) {
      console.error("Google sign in error:", error);
      setMessage("Could not start Google sign in.");
    } finally {
      setIsGoogleLoading(false);
    }
  }

  async function resendVerification() {
    if (!form.email) {
      setMessage("Enter your email first, then request a new verification link.");
      return;
    }

    const response = await fetch(apiUrl("/auth/resend-verification"), {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify({ email: form.email }),
    });
    const data = await response.json();
    setMessage(data.message || "If needed, a new verification link has been sent.");
  }

  return (
    <main className="min-h-screen overflow-hidden bg-[#0a0a0a] px-6 py-10 text-white">
      <div className="pointer-events-none fixed inset-0 bg-[radial-gradient(circle_at_15%_20%,rgba(249,115,22,0.14),transparent_32%),radial-gradient(circle_at_84%_78%,rgba(202,243,0,0.10),transparent_28%)]" />
      <section className="relative mx-auto flex min-h-screen max-w-md items-center justify-center">
        <form
          onSubmit={handleSubmit}
          className="w-full rounded-2xl border border-white/10 bg-[#121212]/80 p-8 shadow-2xl backdrop-blur-xl"
        >
          <Link href="/" className="mb-8 flex items-center gap-3">
            <FitBuddyLogo variant="mark" className="h-14 w-14" />
            <div>
              <p className="text-xs font-black uppercase tracking-[0.24em] text-[#f97316]">
                Fit Buddy
              </p>
              <p className="mt-1 text-sm font-semibold text-[#c5c9ac]">
                Your AI Fitness Companion
              </p>
            </div>
          </Link>

          <p className="text-xs font-black uppercase tracking-[0.32em] text-[#8f9378]">
            Sign in
          </p>
          <h1 className="mt-2 text-4xl font-black uppercase leading-none tracking-tight text-white">
            Welcome back
          </h1>

          <p className="mt-4 text-[#c5c9ac]">
            Pick up your workout, meal plan, check-ins, and AI trainer from one place.
          </p>

          <div className="mt-8 space-y-5">
            <Input
              label="Email"
              name="email"
              value={form.email}
              onChange={handleChange}
              type="email"
            />

            <Input
              label="Password"
              name="password"
              value={form.password}
              onChange={handleChange}
              type="password"
            />
          </div>

          <button
            type="submit"
            className="mt-8 w-full rounded-xl bg-[#caf300] px-6 py-4 text-lg font-black text-[#171e00] transition hover:bg-[#f97316] hover:text-white focus:outline-none focus:ring-2 focus:ring-[#f97316]/60"
          >
            Sign In
          </button>

          <button
            type="button"
            onClick={handleGoogleSignIn}
            disabled={isGoogleLoading}
            className="mt-4 w-full rounded-xl border border-white/10 bg-white/5 px-6 py-4 text-base font-black text-white transition hover:border-[#f97316]/50 hover:bg-[#f97316]/10 disabled:cursor-not-allowed disabled:opacity-60"
          >
            {isGoogleLoading ? "Connecting..." : "Continue with Google"}
          </button>

          <div className="mt-4 flex items-center justify-between text-sm">
            <Link href="/forgot-password" className="font-bold text-[#c5c9ac] transition hover:text-[#f97316]">
              Forgot password?
            </Link>
            {needsVerification && (
              <button
                type="button"
                onClick={resendVerification}
                className="font-bold text-[#f97316] transition hover:text-white"
              >
                Resend verification
              </button>
            )}
          </div>

          {message && (
            <p className="mt-5 rounded-xl border border-red-400/30 bg-red-500/10 p-4 text-sm text-red-200">
              {message}
            </p>
          )}

          <p className="mt-6 text-center text-sm text-[#c5c9ac]">
            Don&apos;t have an account?{" "}
            <Link href="/signup" className="font-black text-[#f97316] transition hover:text-[#caf300]">
              Create profile
            </Link>
          </p>
        </form>
      </section>
    </main>
  );
}


