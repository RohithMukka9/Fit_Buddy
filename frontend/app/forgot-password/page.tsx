"use client";

import Input from "@/components/Input";
import { apiUrl } from "@/lib/api";
import Link from "next/link";
import { useState } from "react";

export default function ForgotPasswordPage() {
  const [email, setEmail] = useState("");
  const [message, setMessage] = useState("");
  const [isSubmitting, setIsSubmitting] = useState(false);
  const successMessage =
    "If an account exists for this email, a reset link has been sent.";

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setMessage("");
    setIsSubmitting(true);

    const controller = new AbortController();
    const timeoutId = window.setTimeout(() => {
      controller.abort();
    }, 20000);

    try {
      const response = await fetch(apiUrl("/auth/forgot-password"), {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({ email }),
        signal: controller.signal,
      });

      if (!response.ok) {
        setMessage("We could not send the reset email right now. Please try again.");
        return;
      }

      setMessage(successMessage);
    } catch (error) {
      console.error("Forgot password error:", error);
      setMessage("We could not send the reset email right now. Please try again.");
    } finally {
      window.clearTimeout(timeoutId);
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
          Password help
        </p>
        <h1 className="mt-3 text-4xl font-black uppercase leading-none">
          Reset Access
        </h1>
        <p className="mt-4 text-[#c5c9ac]">
          Enter your account email and we will send a secure reset link.
        </p>

        <div className="mt-8">
          <Input
            label="Email"
            name="email"
            value={email}
            onChange={(event) => setEmail(event.target.value)}
            type="email"
          />
        </div>

        <button
          type="submit"
          disabled={isSubmitting}
          className="mt-8 w-full rounded-xl bg-[#caf300] px-6 py-4 text-lg font-black text-[#171e00] transition hover:bg-[#f97316] hover:text-white disabled:cursor-not-allowed disabled:opacity-60"
        >
          {isSubmitting ? "Sending..." : "Send Reset Link"}
        </button>

        {message && (
          <p className="mt-5 rounded-xl border border-white/10 bg-white/5 p-4 text-sm text-[#c5c9ac]">
            {message}
          </p>
        )}

        <Link
          href="/signin"
          className="mt-6 block text-center text-sm font-bold text-[#f97316] transition hover:text-white"
        >
          Back to sign in
        </Link>
      </form>
    </main>
  );
}
