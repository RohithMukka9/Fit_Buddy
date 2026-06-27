import { noIndexMetadata } from "@/lib/metadata";

export const metadata = noIndexMetadata("Dashboard");

export default function DashboardLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return children;
}
