import { notFound } from "next/navigation";
import { DashboardScreen } from "@/components/dashboard-screen";
import { navigation } from "@/lib/dashboard";
export default async function WorkspacePage({
  params,
  searchParams,
}: {
  params: Promise<{ section: string }>;
  searchParams: Promise<Record<string, string | string[] | undefined>>;
}) {
  const { section } = await params;
  const selected = navigation.find((n) => n.id === section && n.path !== "/");
  if (!selected) notFound();
  const search = await searchParams;
  const initial = Object.fromEntries(
    Object.entries(search).filter(([, v]) => typeof v === "string"),
  ) as Record<string, string>;
  return <DashboardScreen section={selected.id} initial={initial} />;
}
