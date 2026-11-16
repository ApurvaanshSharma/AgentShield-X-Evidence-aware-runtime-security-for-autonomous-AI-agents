"use client";
import {
  Activity,
  ArrowRight,
  ArrowUpRight,
  Bot,
  Layers3,
  ShieldAlert,
  ShieldCheck,
  Timer,
  Users,
  Waypoints,
} from "lucide-react";
import Link from "next/link";
import { useState } from "react";
import {
  Bars,
  Empty,
  ErrorNotice,
  ExportButton,
  Gate,
  Loading,
  PageTitle,
  Panel,
  RecordsTable,
  RefreshButton,
  Trend,
  useDashboardData,
} from "@/components/dashboard-data";
import { type Overview, stamp } from "@/lib/dashboard";

export function OverviewScreen({ analytics = false }: { analytics?: boolean }) {
  const [window, setWindow] = useState("24h");
  const { data, loading, error, refresh } = useDashboardData<Overview>(
    `/api/dashboard/overview?window=${window}`,
  );
  const m = data?.metrics;
  const metrics = [
    { key: "active_agents", name: "Active agents", icon: Bot, note: "Running a session now" },
    {
      key: "active_sessions",
      name: "Active sessions",
      icon: Layers3,
      note: "Executing now · waiting excluded",
    },
    {
      key: "events_last_minute",
      name: "Events / minute",
      icon: Activity,
      note: "Actual events in the last 60 seconds",
    },
    {
      key: "high_risk_sessions",
      name: "High risk sessions",
      icon: ShieldAlert,
      note: "Latest stored window score",
    },
    {
      key: "denied_proposals",
      name: "Denied proposals",
      icon: ShieldCheck,
      note: "Recorded gateway rejections",
    },
    {
      key: "pending_approvals",
      name: "Awaiting review",
      icon: Users,
      note: "Unexpired pending requests",
    },
    {
      key: "recorded_findings",
      name: "Recorded findings",
      icon: Waypoints,
      note: "Rule matches · intent unconfirmed",
    },
    {
      key: "average_decision_latency_ms",
      name: "Avg. decision latency",
      icon: Timer,
      note: "Not yet instrumented",
    },
  ];
  return (
    <>
      <PageTitle
        title={analytics ? "Risk analytics" : "Runtime overview"}
        description={
          analytics
            ? "Inspect stored risk scores and operational counts. Comparative research results remain unmeasured."
            : "View runtime activity, security decisions and the evidence behind them."
        }
        eyebrow={analytics ? "VALIDATE / ANALYTICS" : "MONITOR / OVERVIEW"}
      >
        <select
          aria-label="Time window"
          className="select"
          value={window}
          onChange={(e) => setWindow(e.target.value)}
        >
          <option value="24h">Last 24 hours</option>
          <option value="7d">Last 7 days</option>
          <option value="all">All retained history</option>
        </select>
        <RefreshButton onClick={refresh} busy={loading} />
        <ExportButton data={data} name={analytics ? "risk-analytics" : "operational-overview"} />
      </PageTitle>
      <Gate>
        <ErrorNotice message={error} />
        {loading && !data ? (
          <Loading />
        ) : data && m ? (
          <>
            {!analytics && (
              <div className="metric-grid">
                {metrics.map(({ key, name, icon: Icon, note }) => (
                  <div key={key} className="metric-card">
                    <div>
                      <span>{name}</span>
                      <Icon size={16} />
                    </div>
                    <strong className={m[key] === null ? "unmeasured" : ""}>
                      {m[key] === null ? "—" : m[key]?.toLocaleString()}
                    </strong>
                    <p>{note}</p>
                  </div>
                ))}
              </div>
            )}
            <div className="overview-chart-grid">
              <Panel
                title="Risk over time"
                detail={`Maximum stored action score per ${data.series.bucket} · ${data.coverage.risk_records} verified assessments`}
                action={
                  <span className="chart-key">
                    <span />
                    Stored score
                  </span>
                }
              >
                <Trend values={data.series.risk} risk />
                <div className="panel-footnote">
                  Risk is a project score, not an attack probability.{" "}
                  {data.coverage.risk_complete
                    ? "All selected assessments are covered."
                    : `Limited to the latest ${data.coverage.risk_limit} of ${data.coverage.risk_total} assessments.`}
                </div>
              </Panel>
              <Panel
                title="Gateway decisions"
                detail="Unique recorded admission / rejection events"
              >
                <div className="decision-summary">
                  <div>
                    <span className="subtle">Admitted</span>
                    <strong>{m.admitted_proposals?.toLocaleString()}</strong>
                  </div>
                  <div>
                    <span className="subtle">Denied</span>
                    <strong className="text-danger">{m.denied_proposals?.toLocaleString()}</strong>
                  </div>
                </div>
                <Bars
                  values={[
                    { label: "Admitted", value: m.admitted_proposals ?? 0 },
                    { label: "Denied", value: m.denied_proposals ?? 0 },
                  ]}
                />
                <Link href="/decisions" className="text-link">
                  Inspect control decisions
                  <ArrowRight size={14} />
                </Link>
              </Panel>
            </div>
            {analytics ? (
              <div className="three-columns">
                <Panel title="Response controls" detail="Includes rechecks and resumed controls">
                  <Bars values={data.series.controls} />
                </Panel>
                <Panel
                  title="Observed sequence patterns"
                  detail="Matches in the selected assessment sample"
                >
                  <Bars values={data.series.patterns} />
                </Panel>
                <Panel title="Research measurements" detail="Phase 16 / 17">
                  <Empty
                    title="Frozen evaluation is available"
                    description="Compare separate scripted and actual-model results, failures and hypotheses in Experiments. Operational totals are not comparative evidence."
                  />
                  <Link className="text-link" href="/experiments">
                    Open research evaluation
                    <ArrowUpRight size={14} />
                  </Link>
                </Panel>
              </div>
            ) : (
              <div className="overview-table-grid">
                <Panel
                  title="Recent sessions"
                  detail={`${m.sessions?.toLocaleString()} created in the selected window`}
                  action={
                    <Link href="/sessions" className="text-link">
                      View all
                      <ArrowUpRight size={14} />
                    </Link>
                  }
                >
                  <RecordsTable
                    kind="sessions"
                    rows={data.recent_sessions}
                    columns={[
                      { key: "goal", name: "Session / task" },
                      { key: "status", name: "Status" },
                      { key: "risk_score", name: "Risk" },
                      { key: "created_at", name: "Created" },
                    ]}
                  />
                </Panel>
                <Panel
                  title="Latest security decisions"
                  detail="Actual stored response controls"
                  action={
                    <Link href="/decisions" className="text-link">
                      All decisions
                      <ArrowUpRight size={14} />
                    </Link>
                  }
                >
                  <div className="decision-feed">
                    {data.recent_decisions.map((r) => (
                      <Link href={`/sessions/${r.session_id}?tab=decisions`} key={r.id}>
                        <span className={`feed-dot ${r.effect === "BLOCK" ? "danger" : ""}`} />
                        <div>
                          <strong>{String(r.effect).replaceAll("_", " ")}</strong>
                          <p>{String(r.tool).replaceAll("_", " ")}</p>
                          <small>{stamp(r.created_at)}</small>
                        </div>
                        <ArrowUpRight size={14} />
                      </Link>
                    ))}
                  </div>
                </Panel>
              </div>
            )}
            <div className="three-columns">
              <Panel title="Events by type" detail="Actual committed audit events">
                <Bars values={data.series.event_types.slice(0, 6)} />
              </Panel>
              <Panel title="Tool activity" detail="Successful tool outcomes only">
                <Bars values={data.series.tools} />
              </Panel>
              <Panel
                title="Event activity"
                detail={`Events per ${data.series.bucket} · latest ${data.coverage.event_bucket_limit} buckets at most`}
              >
                <Trend values={data.series.events} />
              </Panel>
            </div>
            <div className="data-provenance">
              <span className="status-dot" />
              Last checked {stamp(data.generated_at)}
              <span>{data.coverage.current_counts}</span>
            </div>
          </>
        ) : (
          !loading && !error && <Loading />
        )}
      </Gate>
    </>
  );
}
