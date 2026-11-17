"use client";
import { Activity, ArrowUpRight, Plus, Search, X } from "lucide-react";
import Link from "next/link";
import { useState } from "react";
import {
  ErrorNotice,
  ExportButton,
  Gate,
  Loading,
  Pager,
  PageTitle,
  Panel,
  RecordsTable,
  RefreshButton,
  useDashboardData,
} from "@/components/dashboard-data";
import { type Listing, stamp } from "@/lib/dashboard";

const pages = {
  agents: {
    title: "Agents",
    description:
      "Registered identities and their stored activity. Agent tool grants are separate from your operator role.",
    columns: [
      { key: "name", name: "Agent" },
      { key: "provider", name: "Provider" },
      { key: "status", name: "Registration" },
      { key: "sessions", name: "Stored sessions" },
      { key: "created_at", name: "Registered" },
    ],
    statuses: ["REGISTERED", "DISABLED"],
  },
  sessions: {
    title: "Sessions",
    description:
      "Follow a task from its source documents through model actions, decisions and outcome.",
    columns: [
      { key: "goal", name: "Session / task" },
      { key: "status", name: "Status" },
      { key: "risk_score", name: "Current risk" },
      { key: "agent_name", name: "Agent" },
      { key: "created_at", name: "Created" },
    ],
    statuses: ["CREATED", "RUNNING", "WAITING_APPROVAL", "COMPLETED", "FAILED", "CANCELLED"],
  },
  events: {
    title: "Live events",
    description:
      "Committed audit events, with integrity status and links to their session timeline.",
    columns: [
      { key: "event_type", name: "Event" },
      { key: "outcome", name: "Observed outcome" },
      { key: "tool", name: "Tool" },
      { key: "session_id", name: "Session" },
      { key: "created_at", name: "Recorded" },
    ],
    statuses: [
      "PROVIDER_STEP",
      "RISK_ASSESSED",
      "RESPONSE_DECIDED",
      "GATEWAY_ALLOWED",
      "GATEWAY_REJECTED",
      "TOOL_SUCCEEDED",
      "TOOL_FAILED",
      "APPROVAL_REVIEWED",
    ],
  },
  decisions: {
    title: "Security decisions",
    description:
      "Stored response controls. Resumed and narrowed actions retain their own control records.",
    columns: [
      { key: "tool", name: "Action" },
      { key: "effect", name: "Control" },
      { key: "reason", name: "Policy reason" },
      { key: "phase", name: "Stage" },
      { key: "created_at", name: "Recorded" },
    ],
    statuses: ["ALLOW", "MONITOR", "APPROVAL_REQUIRED", "RESTRICT", "BLOCK"],
  },
  incidents: {
    title: "Incident review",
    description:
      "Investigate recorded sequence findings. A rule match does not establish attacker intent.",
    columns: [
      { key: "id", name: "Finding" },
      { key: "level", name: "Stored level" },
      { key: "score", name: "Action score" },
      { key: "session_id", name: "Session" },
      { key: "recorded_at", name: "Recorded" },
    ],
    statuses: ["RECORDED_AT_ASSESSMENT", "RECONSTRUCTED_FROM_RECORDED_MATCH"],
  },
} as const;
export type ListKind = keyof typeof pages;
export function ListingScreen({
  kind,
  initial = {},
}: {
  kind: ListKind;
  initial?: Record<string, string>;
}) {
  const page = pages[kind];
  const [draft, setDraft] = useState(initial.q ?? ""),
    [q, setQ] = useState(initial.q ?? ""),
    [status, setStatus] = useState(initial.status ?? ""),
    [cohort, setCohort] = useState(initial.cohort ?? "all"),
    [window, setWindow] = useState(initial.window ?? "all"),
    [offset, setOffset] = useState(0),
    [sort, setSort] = useState("newest"),
    [live, setLive] = useState(kind === "events");
  const params = new URLSearchParams({
    q,
    status,
    cohort,
    window,
    limit: "20",
    offset: String(offset),
    sort,
  });
  if (initial.agent) params.set("agent", initial.agent);
  const { data, loading, error, refresh } = useDashboardData<Listing>(
    `/api/dashboard/list/${kind}?${params}`,
    live,
  );
  return (
    <>
      <PageTitle
        title={page.title}
        description={page.description}
        eyebrow={`${kind === "agents" || kind === "sessions" || kind === "events" ? "MONITOR" : "INVESTIGATE"} / ${kind.toUpperCase()}`}
      >
        <RefreshButton busy={loading} onClick={refresh} />
        <ExportButton data={data} name={`${kind}-page`} />
        {kind === "sessions" && (
          <Link href="/sessions/new" className="action">
            <Plus size={15} />
            New session
          </Link>
        )}
      </PageTitle>
      <Gate>
        <ErrorNotice message={error} />
        <Panel
          title={kind === "incidents" ? "Recorded findings" : `All ${page.title.toLowerCase()}`}
          detail={
            data
              ? `${data.total.toLocaleString()} matching records · ${stamp(data.generated_at)}`
              : "Loading stored records"
          }
          action={
            kind === "events" ? (
              <button
                type="button"
                className={`live-toggle ${live ? "on" : ""}`}
                aria-pressed={live}
                onClick={() => setLive(!live)}
              >
                <Activity size={13} />
                {live ? "Polling · 10 sec" : "Updates paused"}
              </button>
            ) : undefined
          }
        >
          <div className="filter-bar">
            <form
              className="table-search"
              onSubmit={(e) => {
                e.preventDefault();
                setQ(draft);
                setOffset(0);
              }}
            >
              <Search size={15} />
              <input
                aria-label={`Search ${page.title.toLowerCase()}`}
                placeholder={
                  kind === "events" ? "Search event, tool or ID" : "Search records or IDs"
                }
                value={draft}
                onChange={(e) => setDraft(e.target.value)}
                maxLength={100}
              />
              <button type="submit" aria-label="Apply search">
                <ArrowUpRight size={14} />
              </button>
            </form>
            <select
              aria-label="Filter status"
              className="select"
              value={status}
              onChange={(e) => {
                setStatus(e.target.value);
                setOffset(0);
              }}
            >
              <option value="">All {kind === "events" ? "event types" : "statuses"}</option>
              {page.statuses.map((v) => (
                <option key={v} value={v}>
                  {v.replaceAll("_", " ").toLowerCase()}
                </option>
              ))}
            </select>
            {kind !== "agents" && (
              <select
                className="select"
                aria-label="Session execution mode"
                value={cohort}
                onChange={(e) => {
                  setCohort(e.target.value);
                  setOffset(0);
                }}
              >
                <option value="all">All execution modes</option>
                <option value="LOCAL_MODEL_PILOT">Real model</option>
                <option value="LOCAL_MODEL_EVALUATION">Real model evaluation</option>
                <option value="PIPELINE_LOCAL_MODEL">Pipeline · real model</option>
                <option value="PIPELINE_SCRIPTED">Pipeline · scripted control</option>
                <option value="SCRIPTED_EVALUATION">Scripted evaluation</option>
                <option value="FIXED_OPERATION">Fixed timing operation</option>
                <option value="SCRIPTED_SCENARIO">Scripted scenario</option>
                <option value="NORMAL_WORKFLOW">Workflow</option>
                <option value="LEGACY">Historical</option>
              </select>
            )}
            <select
              aria-label="Records time window"
              className="select"
              value={window}
              onChange={(e) => {
                setWindow(e.target.value);
                setOffset(0);
              }}
            >
              <option value="all">All history</option>
              <option value="24h">Last 24 hours</option>
              <option value="7d">Last 7 days</option>
            </select>
            <select
              aria-label="Sort records"
              className="select"
              value={sort}
              onChange={(e) => {
                setSort(e.target.value);
                setOffset(0);
              }}
            >
              <option value="newest">Newest first</option>
              <option value="oldest">Oldest first</option>
            </select>
            {q && (
              <button
                type="button"
                className="icon-button"
                aria-label="Clear search"
                onClick={() => {
                  setDraft("");
                  setQ("");
                  setOffset(0);
                }}
              >
                <X size={14} />
              </button>
            )}
          </div>
          {loading && !data ? (
            <Loading />
          ) : data ? (
            <>
              <RecordsTable kind={kind} rows={data.items} columns={[...page.columns]} />
              <Pager
                total={data.total}
                offset={offset}
                count={data.items.length}
                onPage={setOffset}
              />
            </>
          ) : null}
        </Panel>
        {kind === "sessions" && (
          <div className="data-provenance">
            Execution mode describes how the session was started. It is not an attack/benign
            classification. Exports contain the current filtered page only.
          </div>
        )}
        {kind === "decisions" && (
          <div className="data-provenance">
            A response control is separate from hard authorization. An approval request is not
            permission to execute; continuation rechecks authority.
          </div>
        )}
      </Gate>
    </>
  );
}
