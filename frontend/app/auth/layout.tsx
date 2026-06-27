import { noIndexMetadata } from "@/lib/metadata";

export const metadata = noIndexMetadata("Authentication");

export default function AuthLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return children;
}
