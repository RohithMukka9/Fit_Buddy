import type { MetadataRoute } from "next";
import { siteConfig } from "@/lib/site";

export default function robots(): MetadataRoute.Robots {
  return {
    rules: [
      {
        userAgent: "*",
        allow: ["/", "/llms.txt", "/sitemap.xml"],
        disallow: [
          "/auth/",
          "/chat",
          "/checkin",
          "/dashboard",
          "/design-preview",
          "/diet",
          "/forgot-password",
          "/profile",
          "/reset-password",
          "/signin",
          "/signup",
          "/verify-email",
          "/workouts",
        ],
      },
    ],
    sitemap: `${siteConfig.url}/sitemap.xml`,
    host: siteConfig.url,
  };
}
