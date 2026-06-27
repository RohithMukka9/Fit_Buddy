import { noIndexMetadata } from "@/lib/metadata";

export const metadata = noIndexMetadata("Diet");

export default function DietLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return children;
}
