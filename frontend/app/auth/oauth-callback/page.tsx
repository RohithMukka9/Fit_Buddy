"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";

export default function OAuthCallbackPage() {
  const router = useRouter();
  const [message, setMessage] = useState("Completing Google sign in...");

  useEffect(() => {
    const params = new URLSearchParams(window.location.search);
    const token = params.get("token");
    const profileId = params.get("profile_id");

    if (!token || !profileId) {
      setMessage("Google sign in did not return a valid session.");
      return;
    }

    localStorage.setItem("token", token);
    localStorage.setItem("profile_id", profileId);
    router.push("/dashboard");
  }, [router]);

  return (
    <main className="flex min-h-screen items-center justify-center bg-[#0a0a0a] px-6 py-10 text-white">
      <section className="w-full max-w-md rounded-2xl border border-white/10 bg-[#121212]/80 p-8 text-center shadow-2xl backdrop-blur-xl">
        <p className="text-xs font-black uppercase tracking-[0.32em] text-[#f97316]">
          Fit Buddy
        </p>
        <h1 className="mt-3 text-4xl font-black uppercase leading-none">
          Google Sign In
        </h1>
        <p className="mt-6 text-[#c5c9ac]">{message}</p>
        <Link
          href="/signin"
          className="mt-8 inline-flex w-full items-center justify-center rounded-xl border border-white/10 bg-white/5 px-6 py-4 text-base font-black text-white transition hover:border-[#f97316]/50 hover:bg-[#f97316]/10"
        >
          Back to Sign In
        </Link>
      </section>
    </main>
  );
}
