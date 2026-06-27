import { noIndexMetadata } from "@/lib/metadata";

export const metadata = noIndexMetadata("Design Preview");

export default function DesignPreviewLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return children;
}
