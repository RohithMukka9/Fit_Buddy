import { noIndexMetadata } from "@/lib/metadata";

export const metadata = noIndexMetadata("Workouts");

export default function WorkoutsLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return children;
}
