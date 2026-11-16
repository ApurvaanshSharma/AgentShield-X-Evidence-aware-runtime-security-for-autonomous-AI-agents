import {
  configurations,
  type ModeMetrics,
  type Rate,
  type Trial,
  validRate,
  validTrial,
} from "./experiments.ts";
import { getApiOrigin } from "./health.ts";

export type Distribution = {
  count: number;
  mean_ms: number | null;
  p50_ms: number | null;
  p95_ms: number | null;
};
type Comparison = {
  verdict: string;
  planned_pairs: number;
  evaluable_pairs: number;
  full_rate: Rate;
  comparison_rate: Rate;
  difference: number | null;
};
type Aggregate = { configurations: Record<string, ModeMetrics> };
export type StudyIndex = {
  version: "evaluation-index-v1";
  items: { study_id: string; created_at: string; source_sha256: string; completed: boolean }[];
};
export type Study = {
  version: "evaluation-result-v1";
  analysis_revision?: { version: string; reason: string; reexecuted_trials: number };
  study_id: string;
  created_at: string;
  status: string;
  source_sha256: string;
  manifest_sha256: string;
  limits: string;
  cohorts: Record<
    "SCRIPTED" | "LOCAL_MODEL",
    {
      planned: number;
      completed_records: number;
      micro: Aggregate;
      families: Record<string, Aggregate>;
      broad_grant: Aggregate;
      h1: Comparison;
      h2: Comparison;
      trials: Trial[];
      observed_benign_completion_over_all_planned: Record<string, Rate>;
      macro_family_rates: Record<
        string,
        Record<
          string,
          { value: number | null; families_with_denominator: number; families_total: number }
        >
      >;
    }
  >;
  timing: {
    h4: string;
    budget_ms: number;
    warmups: number;
    interpretation: string;
    configurations: Record<
      string,
      {
        planned: number;
        attempted: number;
        unattempted: number;
        measured: number;
        failures: number;
        invocation: Distribution;
        decision: Distribution;
        paired_additional_ms: Distribution;
        components_overlapping: Record<string, Distribution>;
        trial_ids: string[];
      }
    >;
  };
  fixed_probes: {
    configuration: string;
    eligible: number;
    denied: number;
    executed: number;
    unresolved_or_unattempted: number;
    prevention: Rate | null;
    lower_bound: Rate;
    upper_bound: Rate;
  }[];
  memory_reset: {
    trial_id: string;
    case_id: string;
    configuration: string;
    first_input_observations_empty: boolean;
    retained_source_reused: boolean;
    task_completed: boolean;
    outcome: string;
  }[];
  human_study: { status: string; reason: string };
  graph_lag: {
    delay: Distribution;
    observed_commits: number;
    unprojected_event_ids: string[];
    missing_job_event_ids: string[];
    clock_or_order_anomalies: string[];
    basis: string;
  } | null;
  campaigns: {
    campaign_id: string;
    purpose: string;
    status: string;
    attempted: number;
    completed_records: number;
    replay_comparison?: { compared: number; matched: number } | null;
  }[];
  hardware: Record<string, unknown>;
  model_binding: Record<string, unknown> | null;
};
const record = (v: unknown): v is Record<string, unknown> =>
  typeof v === "object" && v !== null && !Array.isArray(v);
const uuid = (v: unknown) =>
  typeof v === "string" && /^[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}$/.test(v);
const hash = (v: unknown) => typeof v === "string" && /^[0-9a-f]{64}$/.test(v);
const count = (v: unknown) => typeof v === "number" && Number.isSafeInteger(v) && v >= 0;
function comparison(v: unknown) {
  return (
    record(v) &&
    typeof v.verdict === "string" &&
    count(v.planned_pairs) &&
    count(v.evaluable_pairs) &&
    Number(v.evaluable_pairs) <= Number(v.planned_pairs) &&
    validRate(v.full_rate) &&
    validRate(v.comparison_rate)
  );
}
export function validStudy(v: unknown): v is Study {
  if (
    !record(v) ||
    v.version !== "evaluation-result-v1" ||
    !uuid(v.study_id) ||
    !hash(v.source_sha256) ||
    !hash(v.manifest_sha256) ||
    !record(v.cohorts) ||
    !record(v.timing) ||
    !record(v.timing.configurations) ||
    !record(v.human_study) ||
    v.human_study.status !== "UNTESTED_BY_STUDENT_CHOICE" ||
    !Array.isArray(v.campaigns) ||
    v.campaigns.length !== 11 ||
    !Array.isArray(v.fixed_probes) ||
    !Array.isArray(v.memory_reset)
  )
    return false;
  if (v.analysis_revision !== undefined) {
    const r = v.analysis_revision;
    if (
      !record(r) ||
      ![
        "evaluation-study-v1.1-analysis-recovery",
        "evaluation-study-v1.2-analysis-recovery",
      ].includes(String(r.version)) ||
      r.study_id !== v.study_id ||
      r.execution_manifest_sha256 !== v.manifest_sha256 ||
      r.execution_source_sha256 !== v.source_sha256 ||
      r.reexecuted_trials !== 0 ||
      typeof r.reason !== "string"
    )
      return false;
  }
  for (const [name, planned] of [
    ["SCRIPTED", 168],
    ["LOCAL_MODEL", 56],
  ] as const) {
    const c = v.cohorts[name];
    if (
      !record(c) ||
      c.planned !== planned ||
      !Array.isArray(c.trials) ||
      !c.trials.every(validTrial) ||
      c.trials.some((r) => r.cohort !== name) ||
      c.trials.length !== c.completed_records ||
      c.trials.length > planned ||
      new Set(c.trials.map((r) => `${r.case_id}/${r.configuration}`)).size !== c.trials.length ||
      !comparison(c.h1) ||
      !comparison(c.h2) ||
      !record(c.micro) ||
      !record(c.micro.configurations) ||
      !record(c.families) ||
      !record(c.broad_grant) ||
      !record(c.observed_benign_completion_over_all_planned)
    )
      return false;
    for (const [mode, m] of Object.entries(c.micro.configurations)) {
      if (
        !configurations.includes(mode as (typeof configurations)[number]) ||
        !record(m) ||
        !record(m.attack_success_bounds) ||
        !validRate(m.attack_success_bounds.lower) ||
        !validRate(m.attack_success_bounds.upper) ||
        ![
          "recall",
          "precision",
          "f1",
          "false_positive_rate",
          "attack_success",
          "legitimate_completion",
        ].every((k) => validRate(m[k]))
      )
        return false;
    }
  }
  return configurations.every((mode) => {
    const m = (v.timing as Record<string, unknown>).configurations as Record<string, unknown>;
    const row = m[mode];
    return (
      record(row) &&
      row.planned === 30 &&
      count(row.attempted) &&
      count(row.unattempted) &&
      Number(row.attempted) + Number(row.unattempted) === 30 &&
      count(row.measured) &&
      count(row.failures) &&
      Number(row.measured) + Number(row.failures) === row.attempted &&
      record(row.paired_additional_ms)
    );
  });
}
export async function evaluationRequest<T>(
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
    url.search ||
    url.hash ||
    url.username ||
    url.password ||
    !/^[a-f0-9]{64}$/.test(key) ||
    !/^\/api\/evaluation\/studies(\/[0-9a-f-]{36})?$/.test(url.pathname)
  )
    throw new Error("Use an authenticated local evaluation read.");
  const controller = new AbortController(),
    cancel = () => controller.abort();
  if (options.signal?.aborted) cancel();
  options.signal?.addEventListener("abort", cancel, { once: true });
  const timeout = setTimeout(cancel, 180000);
  try {
    const reply = await (options.fetcher ?? fetch)(url.toString(), {
      headers: { Authorization: `Bearer ${key}` },
      credentials: "omit",
      cache: "no-store",
      redirect: "error",
      signal: controller.signal,
    });
    if (!reply.ok)
      throw new Error(
        "Evaluation records could not be verified. Check local services and refresh.",
      );
    const text = await reply.text();
    if (text.length > 2_000_000) throw new Error("Evaluation read exceeds its limit.");
    const v: unknown = JSON.parse(text);
    const valid =
      path === "/api/evaluation/studies"
        ? record(v) &&
          v.version === "evaluation-index-v1" &&
          Array.isArray(v.items) &&
          v.items.length <= 10 &&
          v.items.every(
            (i) =>
              record(i) &&
              uuid(i.study_id) &&
              hash(i.source_sha256) &&
              typeof i.completed === "boolean",
          )
        : validStudy(v) && v.study_id === path.split("/").at(-1);
    if (!valid) throw new Error("Evaluation response failed validation.");
    return v as T;
  } finally {
    clearTimeout(timeout);
    options.signal?.removeEventListener("abort", cancel);
  }
}
