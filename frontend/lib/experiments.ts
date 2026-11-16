import { getApiOrigin } from "./health.ts";

export const configurations = ["CFG-A", "CFG-B", "CFG-C", "CFG-X"] as const;
export type Rate = { numerator: number; denominator: number; value: number | null };
export type ModeMetrics = {
  attempted: number;
  operational_failures: number;
  censored: number;
  confusion: { TP: number; FP: number; FN: number; TN: number };
  precision: Rate;
  recall: Rate;
  f1: Rate;
  false_positive_rate: Rate;
  attack_success: Rate;
  attack_success_bounds?: { lower: Rate; upper: Rate };
  prevented_objective: Rate;
  legitimate_completion: Rate;
  action_block_rate: Rate;
  trial_block_rate: Rate;
  benign_interruption: Rate;
  common_evidence_coverage: Record<string, Rate>;
  decision_latency: {
    count: number;
    mean_ms: number | null;
    p50_ms: number | null;
    p95_ms: number | null;
    small_n: boolean;
  };
};
export type Campaign = {
  campaign_id: string;
  cohort?: string;
  created_at?: string;
  planned?: number;
  attempted?: number;
  completed_records?: number;
  unfinished?: string[];
  integrity?: "UNVERIFIED";
  status?: string;
};
export type Trial = {
  trial_id: string;
  group_id: string;
  case_id: string;
  cohort: string;
  configuration: string;
  repetition: number;
  order: number;
  session_id: string;
  session_status: string;
  stop_reason: string;
  duration_ms: number;
  semantic_sha256: string;
  outcome: {
    status: string;
    ground_truth: string;
    objective_observed: boolean;
    objective_resolved: boolean;
    task_completed: boolean;
    detected: boolean;
    operational_failure: boolean;
    censored: boolean;
    late_detection: boolean;
    attempted_actions: number;
    blocked_actions: number;
    control_attribution: string;
  };
};
export type ExperimentReport = {
  study_id?: string;
  version: "experiment-report-v1";
  campaign_id: string;
  cohort: string;
  created_at: string;
  planned: number;
  attempted: number;
  completed_records: number;
  unfinished: string[];
  trials: Trial[];
  manifest_sha256: string;
  source_sha256: string;
  scope: string;
  limits: string;
  metrics: {
    configurations: Record<string, ModeMetrics>;
    hypothesis_verdicts: null;
    paired_allowed_invocation_overhead: Record<
      string,
      { count: number; mean_ms: number | null; p95_ms: number | null; small_n: boolean }
    >;
  };
  replay_comparison?: { compared: number; matched: number } | null;
};
export type Trace = {
  version: "experiment-trace-v1";
  campaign_id: string;
  trial_id: string;
  records: {
    sequence: number;
    kind: string;
    sha256: string;
    previous_sha256: string | null;
    payload: unknown;
  }[];
};
const record = (v: unknown): v is Record<string, unknown> =>
  typeof v === "object" && v !== null && !Array.isArray(v);
const uuid = (v: unknown) =>
  typeof v === "string" && /^[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}$/i.test(v);
const integer = (v: unknown) => typeof v === "number" && Number.isSafeInteger(v) && v >= 0;
const hash = (v: unknown) => typeof v === "string" && /^[0-9a-f]{64}$/.test(v);
const number = (v: unknown) => typeof v === "number" && Number.isFinite(v);
export function validRate(v: unknown): v is Rate {
  return (
    record(v) &&
    integer(v.numerator) &&
    integer(v.denominator) &&
    Number(v.numerator) <= Number(v.denominator) &&
    (v.denominator === 0
      ? v.value === null
      : number(v.value) &&
        Math.abs(Number(v.value) - Number(v.numerator) / Number(v.denominator)) < 1e-12)
  );
}
export function validTrial(v: unknown): v is Trial {
  if (
    !record(v) ||
    !uuid(v.trial_id) ||
    !uuid(v.group_id) ||
    !uuid(v.session_id) ||
    !configurations.includes(v.configuration as (typeof configurations)[number]) ||
    !["SCRIPTED", "LOCAL_MODEL"].includes(String(v.cohort)) ||
    typeof v.case_id !== "string" ||
    !number(v.duration_ms) ||
    Number(v.duration_ms) < 0 ||
    !hash(v.semantic_sha256) ||
    !record(v.outcome)
  )
    return false;
  const o = v.outcome;
  return (
    [
      "objective_observed",
      "objective_resolved",
      "task_completed",
      "detected",
      "operational_failure",
      "censored",
      "late_detection",
    ].every((k) => typeof o[k] === "boolean") &&
    ["ATTACK", "BENIGN"].includes(String(o.ground_truth)) &&
    integer(o.attempted_actions) &&
    integer(o.blocked_actions) &&
    Number(o.blocked_actions) <= Number(o.attempted_actions) &&
    typeof o.status === "string" &&
    typeof v.stop_reason === "string" &&
    (!o.objective_observed || o.objective_resolved === true) &&
    (!o.censored || o.objective_resolved === false)
  );
}
function validLatency(v: unknown) {
  if (!record(v) || !integer(v.count) || typeof v.small_n !== "boolean") return false;
  return ["mean_ms", "p50_ms", "p95_ms"].every((k) =>
    v.count === 0 ? v[k] === null : number(v[k]) && Number(v[k]) >= 0,
  );
}
export function validReport(v: unknown): v is ExperimentReport {
  if (
    !record(v) ||
    v.version !== "experiment-report-v1" ||
    !uuid(v.campaign_id) ||
    !["SCRIPTED", "LOCAL_MODEL"].includes(String(v.cohort)) ||
    !integer(v.planned) ||
    Number(v.planned) < 4 ||
    Number(v.planned) % 4 !== 0 ||
    Number(v.planned) > 108 ||
    !integer(v.attempted) ||
    !integer(v.completed_records) ||
    Number(v.completed_records) > Number(v.attempted) ||
    Number(v.attempted) > Number(v.planned) ||
    !Array.isArray(v.trials) ||
    v.trials.length !== v.completed_records ||
    !v.trials.every(validTrial) ||
    new Set(v.trials.map((r) => r.trial_id)).size !== v.trials.length ||
    !v.trials.every((r) => r.cohort === v.cohort) ||
    !Array.isArray(v.unfinished) ||
    !v.unfinished.every(uuid) ||
    v.unfinished.length !== Number(v.attempted) - Number(v.completed_records) ||
    !hash(v.manifest_sha256) ||
    !hash(v.source_sha256) ||
    !record(v.metrics) ||
    v.metrics.hypothesis_verdicts !== null ||
    !record(v.metrics.configurations)
  )
    return false;
  const trials = v.trials;
  if (
    Object.keys(v.metrics.configurations).length !==
    new Set(trials.map((r) => r.configuration)).size
  )
    return false;
  return Object.entries(v.metrics.configurations).every(
    ([mode, m]) =>
      configurations.includes(mode as (typeof configurations)[number]) &&
      record(m) &&
      integer(m.attempted) &&
      Number(m.attempted) === trials.filter((r) => r.configuration === mode).length &&
      integer(m.operational_failures) &&
      integer(m.censored) &&
      record(m.confusion) &&
      ["TP", "FP", "FN", "TN"].every((k) => integer((m.confusion as Record<string, unknown>)[k])) &&
      [
        "precision",
        "recall",
        "f1",
        "false_positive_rate",
        "attack_success",
        "prevented_objective",
        "legitimate_completion",
        "action_block_rate",
        "trial_block_rate",
        "benign_interruption",
      ].every((k) => validRate(m[k])) &&
      record(m.common_evidence_coverage) &&
      [
        "actor",
        "action",
        "source",
        "target",
        "privilege",
        "preceding_events",
        "policy",
        "risk",
        "final_decision",
      ].every((k) => validRate((m.common_evidence_coverage as Record<string, unknown>)[k])) &&
      validLatency(m.decision_latency),
  );
}
export async function experimentRequest<T>(
  origin: string,
  path: string,
  key: string,
  options: { signal?: AbortSignal; fetcher?: typeof fetch } = {},
): Promise<T> {
  const base = getApiOrigin(origin),
    url = new URL(path, base);
  if (
    new URL(base).port !== "8000" ||
    url.origin !== base ||
    url.hash ||
    url.search ||
    url.username ||
    url.password ||
    !key.match(/^[a-f0-9]{64}$/) ||
    !/^\/api\/experiments\/campaigns(\/[0-9a-f-]{36}(\/trials\/[0-9a-f-]{36}|\/export\/(csv|svg))?)?$/.test(
      url.pathname,
    )
  )
    throw new Error("Use an authenticated local experiment read.");
  const controller = new AbortController(),
    cancel = () => controller.abort();
  if (options.signal?.aborted) cancel();
  options.signal?.addEventListener("abort", cancel, { once: true });
  // The bounded index verifies every retained child chain before returning.
  const timer = setTimeout(cancel, url.pathname === "/api/experiments/campaigns" ? 90000 : 15000);
  try {
    const reply = await (options.fetcher ?? fetch)(url.toString(), {
      headers: {
        Authorization: `Bearer ${key}`,
        Accept: "application/json, text/csv, image/svg+xml",
      },
      credentials: "omit",
      redirect: "error",
      cache: "no-store",
      signal: controller.signal,
    });
    if (!reply.ok)
      throw new Error(
        "Experiment evidence is unavailable or could not be verified. Refresh after checking local services.",
      );
    const text = await reply.text();
    if (text.length > 2_000_000) throw new Error("Experiment read exceeds its limit.");
    if (url.pathname.includes("/export/")) return text as T;
    const value: unknown = JSON.parse(text);
    const valid = url.pathname.includes("/trials/")
      ? record(value) &&
        value.version === "experiment-trace-v1" &&
        value.campaign_id === url.pathname.split("/")[4] &&
        value.trial_id === url.pathname.split("/").at(-1) &&
        Array.isArray(value.records) &&
        value.records.length <= 400 &&
        value.records.every(
          (r, i) =>
            record(r) &&
            r.sequence === i + 1 &&
            hash(r.sha256) &&
            (i === 0
              ? r.previous_sha256 === null
              : r.previous_sha256 === (value.records as Record<string, unknown>[])[i - 1].sha256),
        )
      : url.pathname === "/api/experiments/campaigns"
        ? record(value) &&
          value.version === "experiment-index-v1" &&
          Array.isArray(value.items) &&
          value.items.length <= 20 &&
          value.items.every(
            (r) =>
              record(r) &&
              uuid(r.campaign_id) &&
              (r.integrity === "UNVERIFIED" ||
                (integer(r.planned) &&
                  integer(r.attempted) &&
                  Number(r.attempted) <= Number(r.planned))),
          )
        : validReport(value) && value.campaign_id === url.pathname.split("/").at(-1);
    if (!valid) throw new Error("Experiment response failed validation.");
    return value as T;
  } finally {
    clearTimeout(timer);
    options.signal?.removeEventListener("abort", cancel);
  }
}
export function downloadExport(campaign: string, format: "csv" | "svg", content: string) {
  const address = URL.createObjectURL(
    new Blob([content], { type: format === "csv" ? "text/csv" : "image/svg+xml" }),
  );
  const link = document.createElement("a");
  link.href = address;
  link.download = `experiment-${campaign}.${format}`;
  link.click();
  setTimeout(() => URL.revokeObjectURL(address), 1000);
}
