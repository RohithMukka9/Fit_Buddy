import { noIndexMetadata } from "@/lib/metadata";

export const metadata = noIndexMetadata("Check-in");

export default function CheckinLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return children;
}
