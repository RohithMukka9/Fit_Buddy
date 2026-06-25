"use client";

import { API_BASE_URL, apiUrl } from "@/lib/api";
import { useEffect, useRef, useState, type FormEvent } from "react";
import AppRail from "@/components/AppRail";

type ChatMessage = {
  role: "user" | "coach";
  text: string;
};

const starterMessages: ChatMessage[] = [
  {
    role: "coach",
    text: "Hi, I am your AI Trainer. Ask me about training, nutrition, recovery, or progress.",
  },
];

const prompts = [
  {
    icon: "tune",
    label: "Adjust my plan",
    question: "Can you adjust my workout plan for this week?",
    color: "#caf300",
  },
  {
    icon: "pie_chart",
    label: "Explain my macros",
    question: "Can you explain my macros in simple terms?",
    color: "#caf300",
  },
  {
    icon: "favorite",
    label: "I'm sore",
    question: "I am sore today. How should I adjust my workout?",
    color: "#ff6b2c",
  },
  {
    icon: "bakery_dining",
    label: "Recipe ideas",
    question: "Give me a high-protein meal idea for today.",
    color: "#ff6b2c",
  },
];

export default function ChatPage() {
  const [question, setQuestion] = useState("");
  const [messages, setMessages] = useState<ChatMessage[]>(starterMessages);
  const [loading, setLoading] = useState(false);
  const [actionMenuOpen, setActionMenuOpen] = useState(false);
  const [attachMenuOpen, setAttachMenuOpen] = useState(false);
  const messagesEndRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    const saved = localStorage.getItem("coach_chat_history");

    if (!saved) {
      return;
    }

    try {
      const parsed = JSON.parse(saved) as Array<{ role: string; text: string }>;
      const normalized = parsed
        .filter((message) => message.text)
        .map((message) => ({
          role: message.role === "user" ? "user" : "coach",
          text: message.text,
        })) satisfies ChatMessage[];

      if (normalized.length > 0) {
        setMessages(normalized);
      }
    } catch {
      setMessages(starterMessages);
    }
  }, []);

  useEffect(() => {
    localStorage.setItem("coach_chat_history", JSON.stringify(messages));
  }, [messages]);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, loading]);

  async function submitQuestion(nextQuestion: string) {
    const profileId = localStorage.getItem("profile_id");
    const userQuestion = nextQuestion.trim();

    if (!profileId || !userQuestion) {
      return;
    }

    const updatedMessages: ChatMessage[] = [
      ...messages,
      {
        role: "user",
        text: userQuestion,
      },
    ];

    setMessages(updatedMessages);
    setQuestion("");
    setLoading(true);

    try {
      const response = await fetch(apiUrl("/ai-coach"), {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({
          profile_id: Number(profileId),
          question: userQuestion,
          chat_history: updatedMessages.slice(-8),
        }),
      });

      const data = (await response.json()) as { answer?: string };

      setMessages((current) => [
        ...current,
        {
          role: "coach",
          text: data.answer || "Sorry, I could not generate a response.",
        },
      ]);
    } catch (error) {
      console.error("AI Trainer error:", error);
      setMessages((current) => [
        ...current,
        {
          role: "coach",
          text: "Sorry, I could not reach the trainer right now. Please try again.",
        },
      ]);
    } finally {
      setLoading(false);
    }
  }

  function handleAsk(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    void submitQuestion(question);
  }

  function clearChat() {
    setMessages(starterMessages);
    localStorage.removeItem("coach_chat_history");
    setActionMenuOpen(false);
  }

  function exportChat() {
    const transcript = messages
      .map((message) => `${message.role === "user" ? "You" : "AI Trainer"}: ${message.text}`)
      .join("\n\n");
    const blob = new Blob([transcript], { type: "text/plain;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = "vgt-ai-trainer-chat.txt";
    link.click();
    URL.revokeObjectURL(url);
    setActionMenuOpen(false);
  }

  async function copyLastReply() {
    const lastCoachReply = [...messages].reverse().find((message) => message.role === "coach");
    if (lastCoachReply?.text) {
      await navigator.clipboard.writeText(lastCoachReply.text);
    }
    setActionMenuOpen(false);
  }

  function useAttachmentPrompt(label: string) {
    setQuestion(`I want to add a ${label.toLowerCase()} note: `);
    setAttachMenuOpen(false);
  }

  return (
    <main className="min-h-screen bg-[#070809] text-[#e5e2e1]">
      <AppRail active="chat" />

      <section className="min-h-screen px-4 py-4 pb-24 md:ml-28 md:px-6">
        <div className="grid min-h-[calc(100vh-2rem)] gap-4 xl:grid-cols-[1fr_320px]">
          <section className="flex min-h-[760px] flex-col overflow-hidden rounded-2xl border border-white/10 bg-[#0b0d10]/90 shadow-2xl backdrop-blur-xl">
            <header className="flex items-center justify-between border-b border-white/10 p-5 md:p-7">
              <div className="flex items-center gap-5">
                <div className="flex h-16 w-16 items-center justify-center rounded-full bg-[#caf300] text-2xl font-black text-[#171e00]">
                  AI
                </div>
                <div>
                  <h1 className="text-3xl font-black tracking-tight text-white">
                    AI Trainer
                  </h1>
                  <p className="mt-1 text-[#c5c9ac]">
                    <span className="mr-2 inline-block h-3 w-3 rounded-full bg-[#caf300]" />
                    Ready to review training, meals, recovery, and progress
                  </p>
                </div>
              </div>

              <div className="relative">
                <button
                  type="button"
                  onClick={() => setActionMenuOpen((current) => !current)}
                  className="rounded-full p-3 text-[#c5c9ac] transition hover:bg-white/10 hover:text-white"
                  title="Conversation options"
                  aria-label="Conversation options"
                >
                  <span className="material-symbols-outlined">more_vert</span>
                </button>

                {actionMenuOpen && (
                  <div className="absolute right-0 top-12 z-50 w-56 overflow-hidden rounded-2xl border border-white/10 bg-[#121212]/95 p-2 shadow-2xl backdrop-blur-xl">
                    <MenuButton icon="history" label="Clear chat" onClick={clearChat} />
                    <MenuButton icon="download" label="Export transcript" onClick={exportChat} />
                    <MenuButton icon="content_copy" label="Copy last reply" onClick={copyLastReply} />
                  </div>
                )}
              </div>
            </header>

            <div className="flex-1 space-y-6 overflow-y-auto p-5 md:p-7">
              {messages.map((message, index) => (
                <MessageBubble
                  key={`${message.role}-${index}`}
                  message={message}
                />
              ))}

              {loading && (
                <div className="flex items-end gap-4">
                  <CoachBadge />
                  <div className="rounded-2xl border border-[#caf300]/60 bg-[#111418] px-5 py-4">
                    <div className="flex items-center gap-2">
                      <span className="h-2.5 w-2.5 animate-bounce rounded-full bg-[#caf300]" />
                      <span className="h-2.5 w-2.5 animate-bounce rounded-full bg-[#777] [animation-delay:0.15s]" />
                      <span className="h-2.5 w-2.5 animate-bounce rounded-full bg-[#777] [animation-delay:0.3s]" />
                    </div>
                  </div>
                </div>
              )}

              <div ref={messagesEndRef} />
            </div>

            <form onSubmit={handleAsk} className="p-5 md:p-7">
              <div className="flex items-center gap-3 rounded-3xl border border-white/10 bg-[#111418] p-3 shadow-inner">
                <div className="relative">
                  <button
                    type="button"
                    onClick={() => setAttachMenuOpen((current) => !current)}
                    className="flex h-14 w-14 shrink-0 items-center justify-center rounded-2xl bg-white/10 text-[#e5e2e1] transition hover:bg-white/15"
                    title="Attach context"
                    aria-label="Attach context"
                  >
                    <span className="material-symbols-outlined">attach_file</span>
                  </button>

                  {attachMenuOpen && (
                    <div className="absolute bottom-16 left-0 z-50 w-64 overflow-hidden rounded-2xl border border-white/10 bg-[#121212]/95 p-2 shadow-2xl backdrop-blur-xl">
                      <MenuButton icon="photo_camera" label="Progress photo note" onClick={() => useAttachmentPrompt("Progress photo")} />
                      <MenuButton icon="restaurant" label="Meal photo note" onClick={() => useAttachmentPrompt("Meal photo")} />
                      <MenuButton icon="sports_gymnastics" label="Form check note" onClick={() => useAttachmentPrompt("Form check")} />
                      <MenuButton icon="healing" label="Injury note" onClick={() => useAttachmentPrompt("Injury")} />
                    </div>
                  )}
                </div>

                <input
                  value={question}
                  onChange={(event) => setQuestion(event.target.value)}
                  placeholder="Ask anything about your training, nutrition, or recovery..."
                  className="min-w-0 flex-1 rounded-2xl border border-transparent bg-[#1a1d23] px-5 py-4 text-white outline-none placeholder:text-[#8f9378] focus:border-[#caf300]/40"
                />

                <button
                  type="submit"
                  disabled={loading || !question.trim()}
                  className="flex h-14 w-14 shrink-0 items-center justify-center rounded-full bg-[#caf300] text-[#171e00] transition hover:scale-105 disabled:cursor-not-allowed disabled:opacity-50"
                  title="Send"
                >
                  <span className="material-symbols-outlined">send</span>
                </button>
              </div>
            </form>
          </section>

          <aside className="rounded-2xl border border-white/10 bg-[#0b0d10]/90 p-5 shadow-2xl backdrop-blur-xl">
            <div className="mb-7 flex items-center gap-3">
              <span className="material-symbols-outlined text-[#caf300]">
                auto_awesome
              </span>
              <h2 className="text-xl font-black text-white">
                Suggested prompts
              </h2>
            </div>

            <div className="space-y-5">
              {prompts.map((prompt) => (
                <button
                  key={prompt.label}
                  type="button"
                  onClick={() => void submitQuestion(prompt.question)}
                  className="flex w-full items-center gap-4 rounded-2xl border border-white/10 bg-[#171a20] p-5 text-left transition hover:border-[#caf300]/40 hover:bg-[#1f232b]"
                >
                  <span
                    className="material-symbols-outlined text-3xl"
                    style={{ color: prompt.color }}
                  >
                    {prompt.icon}
                  </span>
                  <span className="flex-1 text-lg font-semibold text-white">
                    {prompt.label}
                  </span>
                  <span className="material-symbols-outlined text-[#c5c9ac]">
                    chevron_right
                  </span>
                </button>
              ))}
            </div>
          </aside>
        </div>
      </section>
    </main>
  );
}

function MessageBubble({ message }: { message: ChatMessage }) {
  if (message.role === "user") {
    return (
      <div className="flex justify-end gap-4">
        <div className="max-w-[520px] rounded-3xl bg-[#20242c] px-6 py-4 text-lg leading-7 text-white shadow-xl">
          {message.text}
        </div>
        <UserBadge />
      </div>
    );
  }

  return (
    <div className="flex items-end gap-4">
      <CoachBadge />
      <div className="max-w-[620px] rounded-2xl border border-[#caf300]/70 bg-[#111418] px-6 py-5 text-lg leading-8 text-white shadow-[0_0_22px_rgba(202,243,0,0.08)]">
        {message.text}
        <p className="mt-3 text-sm text-[#c5c9ac]">AI Trainer</p>
      </div>
    </div>
  );
}

function MenuButton({
  icon,
  label,
  onClick,
}: {
  icon: string;
  label: string;
  onClick: () => void;
}) {
  return (
    <button
      type="button"
      onClick={onClick}
      className="flex w-full items-center gap-3 rounded-xl px-3 py-3 text-left text-sm font-bold text-[#e5e2e1] transition hover:bg-[#caf300]/10 hover:text-[#caf300]"
    >
      <span className="material-symbols-outlined text-xl">{icon}</span>
      {label}
    </button>
  );
}

function CoachBadge() {
  return (
    <div className="flex h-14 w-14 shrink-0 items-center justify-center rounded-full bg-[#caf300] text-lg font-black text-[#171e00]">
      AI
    </div>
  );
}

function UserBadge() {
  return (
    <div className="flex h-14 w-14 shrink-0 items-center justify-center rounded-full border border-white/10 bg-[#20242c] font-black text-white">
      Y
    </div>
  );
}


