import { ImageResponse } from "next/og";
import { siteConfig } from "@/lib/site";

export const runtime = "edge";
export const alt = `${siteConfig.name} - ${siteConfig.tagline}`;
export const size = {
  width: 1200,
  height: 630,
};
export const contentType = "image/png";

export default function Image() {
  return new ImageResponse(
    (
      <div
        style={{
          alignItems: "center",
          background:
            "radial-gradient(circle at 22% 30%, rgba(212,255,0,0.28), transparent 34%), #050505",
          color: "white",
          display: "flex",
          height: "100%",
          justifyContent: "space-between",
          padding: "72px",
          width: "100%",
        }}
      >
        <div style={{ display: "flex", flexDirection: "column", gap: 28 }}>
          <div
            style={{
              color: "#D4FF00",
              fontSize: 34,
              fontWeight: 900,
              letterSpacing: 4,
              textTransform: "uppercase",
            }}
          >
            Fit Buddy
          </div>
          <div
            style={{
              fontSize: 92,
              fontWeight: 950,
              letterSpacing: -4,
              lineHeight: 0.92,
              maxWidth: 760,
            }}
          >
            Your AI Fitness Companion
          </div>
          <div
            style={{
              color: "#c5c9ac",
              fontSize: 32,
              lineHeight: 1.35,
              maxWidth: 760,
            }}
          >
            Personalized workouts, nutrition, progress tracking, and coaching.
          </div>
        </div>
        <div
          style={{
            alignItems: "center",
            background: "rgba(212,255,0,0.08)",
            border: "2px solid rgba(212,255,0,0.35)",
            borderRadius: 40,
            display: "flex",
            height: 260,
            justifyContent: "center",
            width: 260,
          }}
        >
          <div
            style={{
              color: "#D4FF00",
              fontSize: 88,
              fontWeight: 950,
              letterSpacing: -8,
            }}
          >
            FB
          </div>
        </div>
      </div>
    ),
    size,
  );
}
