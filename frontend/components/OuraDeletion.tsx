"use client";

import { useState, type FormEvent } from "react";
import Input from "@/components/Input";
import { apiUrl } from "@/lib/api";

export default function OuraDeletion() {
  const [step, setStep] = useState<"request" | "confirm" | "done">("request");
  const [email, setEmail] = useState("");
  const [code, setCode] = useState("");
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (busy || step === "done") return;
    setBusy(true);
    setMessage("");
    try {
      const response = await fetch(apiUrl(`/privacy/oura/${step}`), {
        method: "POST",
        cache: "no-store",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(step === "request" ? { email: email.trim() } : { token: code.trim() }),
      });
      const result = await response.json();
      if (!response.ok) {
        setMessage(typeof result.detail === "string" ? result.detail : "Please try again.");
        return;
      }
      if (step === "request") {
        setStep("confirm");
        setMessage(result.message);
      } else {
        setCode("");
        setEmail("");
        setStep("done");
        setMessage(result.revoked === false
          ? "Fit Buddy removed your Oura connection and data. Revoke access in Oura to finish disconnecting."
          : "Fit Buddy removed your Oura connection and related data.");
      }
    } catch {
      setMessage("We couldn't reach Fit Buddy. Please try again.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div id="oura-deletion" className="scroll-mt-6 border-t border-white/10 pt-5">
      <h3 className="text-lg font-bold text-white">Delete Oura data from Fit Buddy</h3>
      <p className="mt-2 max-w-[75ch]">
        This removes your Oura connection and any related data in Fit Buddy. Your Fit Buddy
        account, Oura account, and other wearable connections stay active.
      </p>
      {step !== "done" && (
        <form onSubmit={submit} className="mt-4 grid max-w-md gap-4">
          {step === "request" ? (
            <Input
              label="Fit Buddy account email"
              name="email"
              type="email"
              value={email}
              onChange={(event) => setEmail(event.target.value)}
            />
          ) : (
            <Input
              label="One-time code from your email"
              name="code"
              type="password"
              value={code}
              onChange={(event) => setCode(event.target.value)}
            />
          )}
          <button
            type="submit"
            disabled={busy || !(step === "request" ? email.trim() : code.trim())}
            className={`rounded-xl px-5 py-3 text-sm font-bold disabled:opacity-50 ${
              step === "request" ? "bg-[#caf300] text-black" : "bg-red-500 text-white"
            }`}
          >
            {busy ? "Please wait…" : step === "request" ? "Email me a code" : "Confirm Oura deletion"}
          </button>
          {step === "confirm" && (
            <button
              type="button"
              disabled={busy}
              onClick={() => {
                setCode("");
                setMessage("");
                setStep("request");
              }}
              className="text-left text-sm font-semibold text-[#d4ff00] hover:underline"
            >
              Request a new code
            </button>
          )}
        </form>
      )}
      <p role="status" className="mt-3 text-sm text-white">{message}</p>
    </div>
  );
}
