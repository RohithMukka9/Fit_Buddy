import { noIndexMetadata } from "@/lib/metadata";

export const metadata = noIndexMetadata("AI Trainer");

export default function ChatLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return children;
}
