import { notFound } from "next/navigation";
import { InvestigationScreen } from "@/components/dashboard-investigation";
import { uuid } from "@/lib/dashboard";
export default async function SessionPage({
  params,
  searchParams,
}: {
  params: Promise<{ id: string }>;
  searchParams: Promise<{ tab?: string }>;
}) {
  const { id } = await params;
  if (!uuid(id)) notFound();
  const search = await searchParams;
  const tab = [
    "overview",
    "timeline",
    "decisions",
    "model activity",
    "evidence",
    "human review",
  ].includes(search.tab ?? "")
    ? search.tab
    : "overview";
  return <InvestigationScreen id={id} initialTab={tab} />;
}
