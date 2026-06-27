import { noIndexMetadata } from "@/lib/metadata";

export const metadata = noIndexMetadata("Verify Email");

export default function VerifyEmailLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return children;
}
