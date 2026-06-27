import { noIndexMetadata } from "@/lib/metadata";

export const metadata = noIndexMetadata("Sign In");

export default function SigninLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return children;
}
