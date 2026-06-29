"use client";

import Input from "@/components/Input";
import { apiUrl } from "@/lib/api";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";

export default function ResetPasswordPage() {
  const router = useRouter();
  const [token, setToken] = useState("");
  const [password, setPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [message, setMessage] = useState("");
  const [isSubmitting, setIsSubmitting] = useState(false);

  useEffect(() => {
    const resetToken = new URLSearchParams(window.location.search).get("token");
    if (!resetToken) {
      setMessage("Reset link is missing a token.");
      return;
    }
    setToken(resetToken);
  }, []);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setMessage("");

    if (password.length < 8) {
      setMessage("Password must be at least 8 characters.");
      return;
    }

    if (password !== confirmPassword) {
      setMessage("Passwords do not match.");
      return;
    }

    setIsSubmitting(true);

    try {
      const response = await fetch(apiUrl("/auth/reset-password"), {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({
          token,
          new_password: password,
        }),
      });
      const data = await response.json();

      if (!response.ok) {
        setMessage(data.detail || "Reset link is invalid or expired.");
        return;
      }

      router.push("/signin?reset=success");
    } catch (error) {
      console.error("Reset password error:", error);
      setMessage("Could not reset your password. Please try again.");
    } finally {
      setIsSubmitting(false);
    }
  }

  return (
    <main className="flex min-h-screen items-center justify-center bg-[#0a0a0a] px-6 py-10 text-white">
      <form
        onSubmit={handleSubmit}
        className="w-full max-w-md rounded-2xl border border-white/10 bg-[#121212]/80 p-8 shadow-2xl backdrop-blur-xl"
      >
        <p className="text-xs font-black uppercase tracking-[0.32em] text-[#f97316]">
          Account security
        </p>
        <h1 className="mt-3 text-4xl font-black uppercase leading-none">
          New Password
        </h1>
        <p className="mt-4 text-[#c5c9ac]">
          Choose a new password with at least 8 characters.
        </p>

        <div className="mt-8">
          <Input
            label="New password"
            name="password"
            value={password}
            onChange={(event) => setPassword(event.target.value)}
            type="password"
          />
          <div className="mt-5">
            <Input
              label="Confirm password"
              name="confirmPassword"
              value={confirmPassword}
              onChange={(event) => setConfirmPassword(event.target.value)}
              type="password"
            />
          </div>
        </div>

        <button
          type="submit"
          disabled={!token || isSubmitting || password.length < 8 || password !== confirmPassword}
          className="mt-8 w-full rounded-xl bg-[#caf300] px-6 py-4 text-lg font-black text-[#171e00] transition hover:bg-[#f97316] hover:text-white disabled:cursor-not-allowed disabled:opacity-60"
        >
          {isSubmitting ? "Updating..." : "Update Password"}
        </button>

        {message && (
          <p className="mt-5 rounded-xl border border-red-400/30 bg-red-500/10 p-4 text-sm text-red-200">
            {message}
          </p>
        )}
      </form>
    </main>
  );
}
