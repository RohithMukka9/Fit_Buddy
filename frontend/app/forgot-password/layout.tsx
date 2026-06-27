import { noIndexMetadata } from "@/lib/metadata";

export const metadata = noIndexMetadata("Forgot Password");

export default function ForgotPasswordLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return children;
}
