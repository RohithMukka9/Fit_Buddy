import { noIndexMetadata } from "@/lib/metadata";

export const metadata = noIndexMetadata("Reset Password");

export default function ResetPasswordLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return children;
}
