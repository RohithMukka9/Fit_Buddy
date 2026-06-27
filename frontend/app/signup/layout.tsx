import { noIndexMetadata } from "@/lib/metadata";

export const metadata = noIndexMetadata("Sign Up");

export default function SignupLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return children;
}
