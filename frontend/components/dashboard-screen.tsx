"use client";
import { useRouter } from "next/navigation";
import { useEffect } from "react";
import { ListingScreen, type ListKind } from "@/components/dashboard-lists";
import { OverviewScreen } from "@/components/dashboard-overview";
import {
  ConfigurationScreen,
  EvidenceScreen,
  HealthScreen,
  ReviewScreen,
  RunScreen,
} from "@/components/dashboard-workspaces";
import { ExperimentScreen } from "@/components/experiment-screen";
import { PipelineScreen } from "@/components/pipeline-screen";
import type { Section } from "@/lib/dashboard";
export function DashboardScreen({
  section,
  initial = {},
}: {
  section: Section;
  initial?: Record<string, string>;
}) {
  const router = useRouter();
  useEffect(() => {
    const target = {
      "#agent-lab": "/sessions/new",
      "#attack-simulator": "/simulator",
      "#evidence": "/evidence",
    }[window.location.hash];
    if (target) router.replace(target);
  }, [router]);
  if (section === "dashboard" || section === "analytics")
    return <OverviewScreen analytics={section === "analytics"} />;
  if (["agents", "sessions", "events", "decisions", "incidents"].includes(section))
    return (
      <ListingScreen
        key={section + JSON.stringify(initial)}
        kind={section as ListKind}
        initial={initial}
      />
    );
  if (section === "simulator") return <RunScreen simulator />;
  if (section === "approvals") return <ReviewScreen initialSession={initial.session} />;
  if (section === "evidence")
    return <EvidenceScreen initialSession={initial.session} incident={initial.incident} />;
  if (section === "health") return <HealthScreen />;
  if (section === "experiments") return <ExperimentScreen />;
  if (section === "pipelines") return <PipelineScreen initialRun={initial.run} />;
  return <ConfigurationScreen policy={section === "policies"} />;
}
