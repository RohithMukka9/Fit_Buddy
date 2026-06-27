import { noIndexMetadata } from "@/lib/metadata";

export const metadata = noIndexMetadata("Profile");

export default function ProfileLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return children;
}
