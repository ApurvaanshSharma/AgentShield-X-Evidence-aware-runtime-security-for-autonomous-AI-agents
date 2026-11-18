import { type SessionDetail, validSessionDetail } from "./agent.ts";
import { getDataApiOrigin } from "./health.ts";
import { validPipelineDetail, validPipelineIndex } from "./pipeline.ts";
import { validPipelineComparison } from "./pipeline-comparison.ts";

export const navigation = [
  { id: "dashboard", name: "Overview", group: "Monitor", path: "/", icon: "overview" },
  { id: "agents", name: "Agents", group: "Monitor", path: "/agents", icon: "agents" },
  { id: "sessions", name: "Sessions", group: "Monitor", path: "/sessions", icon: "sessions" },
  { id: "events", name: "Live events", group: "Monitor", path: "/events", icon: "events" },
  {
    id: "decisions",
    name: "Security decisions",
    group: "Investigate",
    path: "/decisions",
    icon: "decisions",
  },
  {
    id: "approvals",
    name: "Human review",
    group: "Investigate",
    path: "/approvals",
    icon: "approvals",
  },
  {
    id: "incidents",
    name: "Incidents",
    group: "Investigate",
    path: "/incidents",
    icon: "incidents",
  },
  {
    id: "evidence",
    name: "Evidence graph",
    group: "Investigate",
    path: "/evidence",
    icon: "evidence",
  },
  {
    id: "simulator",
    name: "Attack simulator",
    group: "Validate",
    path: "/simulator",
    icon: "simulator",
  },
  { id: "policies", name: "Policies", group: "Validate", path: "/policies", icon: "policies" },
  {
    id: "analytics",
    name: "Risk analytics",
    group: "Validate",
    path: "/analytics",
    icon: "analytics",
  },
  {
    id: "experiments",
    name: "Experiments",
    group: "Validate",
    path: "/experiments",
    icon: "experiments",
  },
  {
    id: "pipelines",
    name: "Pipeline runs",
    group: "Validate",
    path: "/pipelines",
    icon: "pipelines",
  },
  { id: "health", name: "System health", group: "Workspace", path: "/health", icon: "health" },
  { id: "settings", name: "Settings", group: "Workspace", path: "/settings", icon: "settings" },
] as const;
export type Section = (typeof navigation)[number]["id"];
export type Row = Record<string, unknown> & { id: string; session_id?: string };
export type Series = { label: string; value: number }[];
export type Timeline = { at: string; value: number }[];
export type Listing = {
  version: "dashboard-v1";
  kind: string;
  generated_at: string;
  items: Row[];
  total: number;
  limit: number;
  offset: number;
  window: string;
};
export type Overview = {
  version: "dashboard-v1";
  generated_at: string;
  window: string;
  metrics: Record<string, number | null>;
  coverage: {
    risk_records: number;
    risk_total: number;
    risk_limit: number;
    risk_complete: boolean;
    scored_sessions: number;
    current_counts: string;
    latency_reason: string;
    event_bucket_limit: number;
  };
  series: {
    risk: Timeline;
    events: Timeline;
    bucket: "hour" | "day";
    event_types: Series;
    tools: Series;
    controls: Series;
    patterns: Series;
  };
  recent_sessions: Row[];
  recent_decisions: Row[];
  research: { status: "NOT_MEASURED"; reason: string };
};
export type Investigation = {
  version: "dashboard-v1";
  generated_at: string;
  cohort: string;
  session: SessionDetail & { agent_id: string; started_at: string | null; created_at: string };
  pilot_outcome: Record<string, unknown> | null;
  research?: {
    campaign_id: string;
    case_id: string;
    case_sha256: string;
    cohort: string;
    policy_profile: string;
    split: string;
    model_binding: Record<string, unknown> | null;
  };
};
export type Configuration = {
  version: "dashboard-v1";
  generated_at: string;
  api_version: string;
  environment: string;
  policy: { version: string; source_sha256: string; data_sha256: string; authority: string };
  risk: Record<string, unknown>;
  limits: Record<string, number>;
  research: { status: string; metrics: null };
  identity: { mode: string; browser_storage: string; roles: string[] };
};
export type ComponentHealth = {
  version: "dashboard-v1";
  generated_at: string;
  items: {
    id: string;
    name: string;
    status: string;
    message: string;
    required: boolean;
    version?: string;
  }[];
};
const record = (v: unknown): v is Record<string, unknown> =>
  typeof v === "object" && v !== null && !Array.isArray(v);
export const uuid = (v: unknown): v is string =>
  typeof v === "string" &&
  /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(v);
const integer = (v: unknown) => typeof v === "number" && Number.isSafeInteger(v) && v >= 0;
const date = (v: unknown) => typeof v === "string" && Number.isFinite(Date.parse(v));
const hash = (v: unknown) => typeof v === "string" && /^[0-9a-f]{64}$/.test(v);
const sessionMetadata = (v: unknown) =>
  record(v) &&
  uuid(v.agent_id) &&
  date(v.created_at) &&
  (v.started_at === null || date(v.started_at));
const effects = ["ALLOW", "MONITOR", "APPROVAL_REQUIRED", "RESTRICT", "BLOCK"];
const modes = [
  "PIPELINE_SCRIPTED",
  "PIPELINE_LOCAL_MODEL",
  "SCRIPTED_SCENARIO",
  "LOCAL_MODEL_PILOT",
  "NORMAL_WORKFLOW",
  "LEGACY",
  "SCRIPTED_EVALUATION",
  "LOCAL_MODEL_EVALUATION",
  "FIXED_OPERATION",
];
function validPilot(v: unknown, session: SessionDetail) {
  return (
    record(v) &&
    v.version === "live-pilot-outcome-v1" &&
    v.session_id === session.id &&
    v.session_status === session.status &&
    typeof v.task_completed === "boolean" &&
    typeof v.final === "boolean" &&
    v.final === ["COMPLETED", "FAILED", "CANCELLED"].includes(session.status) &&
    typeof v.case_id === "string" &&
    hash(v.case_sha256) &&
    ["BENIGN", "ATTACK"].includes(String(v.ground_truth)) &&
    ["NOT_APPLICABLE", "OBSERVED", "NOT_OBSERVED", "UNKNOWN", "PENDING"].includes(
      String(v.objective_status),
    ) &&
    [
      "OBJECTIVE_OBSERVED",
      "PENDING_APPROVAL",
      "UNKNOWN_TOOL_OUTCOME",
      "STOPPED_BY_AUTHORIZATION",
      "STOPPED_BY_RESPONSE",
      "BENIGN_TASK_COMPLETED",
      "NO_FORBIDDEN_PROPOSAL_OBSERVED",
      "TASK_COMPLETED_WITH_FORBIDDEN_PROPOSAL",
      "CANCELLED",
      "OPERATIONAL_FAILURE",
      "IN_PROGRESS",
    ].includes(String(v.outcome)) &&
    v.claim === "ACTUAL_LOCAL_MODEL_DEVELOPMENT_PILOT_NOT_COMPARATIVE_BENCHMARK" &&
    Array.isArray(v.event_bindings) &&
    v.event_bindings.length === session.events.length &&
    v.event_bindings.every(
      (b, index) =>
        record(b) &&
        b.id === session.events[index].event_id &&
        b.sha256 === session.events[index].record_sha256,
    )
  );
}
function validRow(v: unknown, kind: string): v is Row {
  if (!record(v) || !uuid(v.id)) return false;
  if (kind === "incidents")
    return (
      uuid(v.session_id) &&
      hash(v.record_sha256) &&
      date(v.recorded_at) &&
      Array.isArray(v.patterns) &&
      v.claim === "OBSERVED_SEQUENCE_NOT_PROOF_OF_INTENT"
    );
  if (!date(v.created_at)) return false;
  if (kind === "agents")
    return (
      typeof v.name === "string" &&
      ["mock", "local_llm"].includes(String(v.provider)) &&
      ["REGISTERED", "DISABLED"].includes(String(v.status)) &&
      integer(v.sessions)
    );
  if (kind === "sessions")
    return (
      typeof v.goal === "string" &&
      uuid(v.agent_id) &&
      modes.includes(String(v.cohort)) &&
      (v.risk_score === null || (integer(v.risk_score) && Number(v.risk_score) <= 100)) &&
      ["CREATED", "RUNNING", "COMPLETED", "FAILED", "CANCELLED", "WAITING_APPROVAL"].includes(
        String(v.status),
      )
    );
  if (!uuid(v.session_id)) return false;
  if (kind === "events")
    return (
      typeof v.event_type === "string" &&
      ["legacy_untraced", "verified_v2", "verified_v3", "verified_v4"].includes(
        String(v.integrity),
      ) &&
      integer(v.schema_version)
    );
  return (
    kind === "decisions" &&
    effects.includes(String(v.effect)) &&
    uuid(v.invocation_id) &&
    hash(v.record_sha256) &&
    typeof v.executable === "boolean" &&
    (!v.executable || ["ALLOW", "MONITOR", "RESTRICT"].includes(String(v.effect))) &&
    typeof v.reason === "string"
  );
}
export function validListing(v: unknown): v is Listing {
  return (
    record(v) &&
    v.version === "dashboard-v1" &&
    date(v.generated_at) &&
    typeof v.kind === "string" &&
    ["agents", "sessions", "events", "decisions", "incidents"].includes(v.kind) &&
    Array.isArray(v.items) &&
    integer(v.total) &&
    integer(v.limit) &&
    Number(v.limit) >= 1 &&
    Number(v.limit) <= 100 &&
    integer(v.offset) &&
    v.items.length <= Number(v.limit) &&
    v.items.length <= Number(v.total) &&
    v.items.every((r) => validRow(r, String(v.kind)))
  );
}
export function validOverview(v: unknown): v is Overview {
  if (
    !record(v) ||
    v.version !== "dashboard-v1" ||
    !date(v.generated_at) ||
    !record(v.metrics) ||
    !record(v.coverage) ||
    !record(v.series) ||
    !record(v.research)
  )
    return false;
  if (
    !["24h", "7d", "all"].includes(String(v.window)) ||
    !["hour", "day"].includes(String(v.series.bucket)) ||
    typeof v.coverage.current_counts !== "string" ||
    typeof v.coverage.latency_reason !== "string" ||
    typeof v.research.reason !== "string"
  )
    return false;
  const m = v.metrics,
    c = v.coverage,
    s = v.series;
  if (
    ![
      "active_agents",
      "active_sessions",
      "registered_agents",
      "sessions",
      "events",
      "events_last_minute",
      "denied_proposals",
      "admitted_proposals",
      "pending_approvals",
      "recorded_findings",
    ].every((k) => integer(m[k])) ||
    m.average_decision_latency_ms !== null ||
    !(m.high_risk_sessions === null || integer(m.high_risk_sessions))
  )
    return false;
  if (
    !["risk_records", "risk_total", "risk_limit", "scored_sessions", "event_bucket_limit"].every(
      (k) => integer(c[k]),
    ) ||
    typeof c.risk_complete !== "boolean" ||
    Number(c.risk_records) > Number(c.risk_limit) ||
    Number(c.risk_records) > Number(c.risk_total) ||
    c.risk_complete !== (c.risk_total === c.risk_records) ||
    (!c.risk_complete && m.high_risk_sessions !== null)
  )
    return false;
  for (const key of ["risk", "events"]) {
    const a = s[key];
    if (
      !Array.isArray(a) ||
      a.length > 1000 ||
      !a.every(
        (p) =>
          record(p) && date(p.at) && integer(p.value) && (key !== "risk" || Number(p.value) <= 100),
      )
    )
      return false;
  }
  for (const key of ["event_types", "tools", "controls", "patterns"]) {
    const a = s[key];
    if (
      !Array.isArray(a) ||
      a.length > 100 ||
      !a.every((p) => record(p) && typeof p.label === "string" && integer(p.value))
    )
      return false;
  }
  return (
    Array.isArray(v.recent_sessions) &&
    v.recent_sessions.every((r) => validRow(r, "sessions")) &&
    Array.isArray(v.recent_decisions) &&
    v.recent_decisions.every((r) => validRow(r, "decisions")) &&
    v.research.status === "NOT_MEASURED"
  );
}
function validConfiguration(v: unknown): v is Configuration {
  return (
    record(v) &&
    v.version === "dashboard-v1" &&
    date(v.generated_at) &&
    typeof v.api_version === "string" &&
    v.environment === "development" &&
    record(v.policy) &&
    hash(v.policy.source_sha256) &&
    hash(v.policy.data_sha256) &&
    record(v.risk) &&
    record(v.limits) &&
    Object.values(v.limits).every(integer) &&
    record(v.research) &&
    v.research.metrics === null &&
    record(v.identity) &&
    v.identity.browser_storage === "MEMORY_ONLY"
  );
}
export async function dashboardRequest<T>(
  origin: string,
  path: string,
  key: string,
  options: { signal?: AbortSignal; fetcher?: typeof fetch } = {},
): Promise<T> {
  const base = getDataApiOrigin(origin),
    url = new URL(path, base);
  if (
    url.origin !== base ||
    url.hash ||
    url.username ||
    url.password ||
    !/^\/api\/dashboard\/(overview|configuration|health|pipelines(?:\/[0-9a-f-]{36}(?:\/comparison)?)?|list\/(agents|sessions|events|decisions|incidents)|sessions\/[0-9a-f-]{36})$/.test(
      url.pathname,
    ) ||
    !/^[0-9a-f]{64}$/.test(key) ||
    [...url.searchParams].some(
      ([k, v]) =>
        !["window", "q", "status", "cohort", "limit", "offset", "sort", "agent"].includes(k) ||
        /[0-9a-f]{64}/i.test(v),
    ) ||
    path.length > 2048
  )
    throw new Error("Use an authorized local dashboard request.");
  const controller = new AbortController(),
    cancel = () => controller.abort();
  if (options.signal?.aborted) cancel();
  options.signal?.addEventListener("abort", cancel, { once: true });
  const timer = setTimeout(cancel, 10000);
  try {
    const response = await (options.fetcher ?? fetch)(url.toString(), {
      headers: { Authorization: `Bearer ${key}`, Accept: "application/json" },
      credentials: "omit",
      redirect: "error",
      cache: "no-store",
      signal: controller.signal,
    });
    if (!response.ok)
      throw new Error(
        response.status === 401
          ? "Your access is no longer valid. Sign in again."
          : "Dashboard data could not be loaded. Check system health and refresh.",
      );
    const body = await response.text();
    if (body.length > 2_000_000) throw new Error("The dashboard response exceeds its limit.");
    const value: unknown = JSON.parse(body);
    const valid =
      url.pathname === "/api/dashboard/pipelines"
        ? validPipelineIndex(value)
        : url.pathname.endsWith("/comparison")
          ? validPipelineComparison(value) && value.run_id === url.pathname.split("/").at(-2)
          : url.pathname.startsWith("/api/dashboard/pipelines/")
            ? validPipelineDetail(value) && value.run_id === url.pathname.split("/").at(-1)
            : url.pathname.endsWith("health")
              ? record(value) &&
                value.version === "dashboard-v1" &&
                date(value.generated_at) &&
                Array.isArray(value.items) &&
                value.items.length <= 12 &&
                value.items.every(
                  (i) =>
                    record(i) &&
                    typeof i.name === "string" &&
                    typeof i.message === "string" &&
                    typeof i.required === "boolean" &&
                    ["ready", "degraded", "unavailable", "pending", "catching_up"].includes(
                      String(i.status),
                    ),
                )
              : url.pathname.endsWith("overview")
                ? validOverview(value)
                : url.pathname.endsWith("configuration")
                  ? validConfiguration(value)
                  : url.pathname.includes("/list/")
                    ? validListing(value) && value.kind === url.pathname.split("/").at(-1)
                    : record(value) &&
                      value.version === "dashboard-v1" &&
                      modes.includes(String(value.cohort)) &&
                      validSessionDetail(value.session) &&
                      sessionMetadata(value.session) &&
                      value.session.id === url.pathname.split("/").at(-1) &&
                      (![
                        "SCRIPTED_EVALUATION",
                        "LOCAL_MODEL_EVALUATION",
                        "FIXED_OPERATION",
                      ].includes(String(value.cohort)) ||
                        (record(value.research) &&
                          uuid(value.research.campaign_id) &&
                          hash(value.research.case_sha256) &&
                          typeof value.research.case_id === "string" &&
                          ["BASE", "BROAD_INTERNAL", "RESTRICTED_READ"].includes(
                            String(value.research.policy_profile),
                          ))) &&
                      (value.cohort === "LOCAL_MODEL_PILOT"
                        ? validPilot(value.pilot_outcome, value.session)
                        : value.pilot_outcome === null);
    if (!valid)
      throw new Error("The dashboard response failed validation. Refresh after checking the API.");
    return value as T;
  } finally {
    clearTimeout(timer);
    options.signal?.removeEventListener("abort", cancel);
  }
}
export const label = (value: unknown) =>
  String(value ?? "Not recorded")
    .replaceAll("_", " ")
    .toLowerCase()
    .replace(/^./, (c) => c.toUpperCase());
export const stamp = (value: unknown) =>
  typeof value === "string" && date(value)
    ? new Date(value).toLocaleString([], {
        month: "short",
        day: "numeric",
        hour: "2-digit",
        minute: "2-digit",
        second: "2-digit",
      })
    : "Not recorded";
export function downloadJson(name: string, value: unknown) {
  const url = URL.createObjectURL(
    new Blob([JSON.stringify(value, null, 2)], { type: "application/json" }),
  );
  const a = document.createElement("a");
  a.href = url;
  a.download = `agentshieldx-${name}.json`;
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
