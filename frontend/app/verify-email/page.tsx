"use client";

import { apiUrl } from "@/lib/api";
import Link from "next/link";
import { useEffect, useState } from "react";

export default function VerifyEmailPage() {
  const [status, setStatus] = useState("Verifying your email...");
  const [isSuccess, setIsSuccess] = useState(false);

  useEffect(() => {
    const token = new URLSearchParams(window.location.search).get("token");

    if (!token) {
      setStatus("Verification link is missing a token.");
      return;
    }

    async function verifyEmail() {
      try {
        const response = await fetch(apiUrl("/auth/verify-email"), {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
          },
          body: JSON.stringify({ token }),
        });
        const data = await response.json();

        if (!response.ok) {
          setStatus(data.detail || "Verification link is invalid or expired.");
          return;
        }

        setIsSuccess(true);
        setStatus("Email verified. You can sign in now.");
      } catch (error) {
        console.error("Verify email error:", error);
        setStatus("Could not verify your email. Please try again.");
      }
    }

    verifyEmail();
  }, []);

  return (
    <main className="flex min-h-screen items-center justify-center bg-[#0a0a0a] px-6 py-10 text-white">
      <section className="w-full max-w-md rounded-2xl border border-white/10 bg-[#121212]/80 p-8 text-center shadow-2xl backdrop-blur-xl">
        <p className="text-xs font-black uppercase tracking-[0.32em] text-[#f97316]">
          Fit Buddy
        </p>
        <h1 className="mt-3 text-4xl font-black uppercase leading-none">
          Email Verification
        </h1>
        <p className={`mt-6 text-base ${isSuccess ? "text-[#caf300]" : "text-[#c5c9ac]"}`}>
          {status}
        </p>
        <Link
          href="/signin"
          className="mt-8 inline-flex w-full items-center justify-center rounded-xl bg-[#caf300] px-6 py-4 text-lg font-black text-[#171e00] transition hover:bg-[#f97316] hover:text-white"
        >
          Go to Sign In
        </Link>
      </section>
    </main>
  );
}
