import { DashboardScreen } from "@/components/dashboard-screen";
export default async function SessionsPage({
  searchParams,
}: {
  searchParams: Promise<Record<string, string | string[] | undefined>>;
}) {
  const values = await searchParams;
  const initial = Object.fromEntries(
    Object.entries(values).filter(([, v]) => typeof v === "string"),
  ) as Record<string, string>;
  return <DashboardScreen section="sessions" initial={initial} />;
}
