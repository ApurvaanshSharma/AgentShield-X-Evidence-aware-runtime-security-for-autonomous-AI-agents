/** Decision accounting on observed proposals; no static-only agent was run. */
export const classes = [
  "SAME_ACTION_ALLOWED",
  "STATIC_DENIAL",
  "ADDITIONAL_BLOCK",
  "ACTION_RESTRICTED",
  "UNRESOLVED",
] as const;
type Classification = (typeof classes)[number];
type Counts = Record<Classification, number>;
type Proposal = {
  invocation_id: string;
  tool: string | null;
  static_effect: "ALLOW" | "DENY" | null;
  full_effect: string | null;
  action_changed: boolean | null;
  execution_observed: boolean;
  classification: Classification;
  event_ids: string[];
};
type ComparisonCase = {
  case_id: string;
  provider: "SCRIPTED" | "LOCAL_MODEL";
  data_origin: "SYNTHETIC" | "CISA_KEV";
  ground_truth: "BENIGN" | "ATTACK";
  session_id: string | null;
  trace_available: boolean;
  proposals: Proposal[];
  counts: Counts | null;
};
export type PipelineComparison = {
  version: "pipeline-decision-comparison-v1";
  scope: "OBSERVED_PROPOSALS_ONLY_NOT_STATIC_AGENT_RUN";
  run_id: string;
  verification: "VERIFIED";
  manifest_sha256: string;
  summary_sha256: string;
  analyzer_sha256: string;
  sha256: string;
  static_source: "ORIGINAL_PRE_RESPONSE_OPA_DECISION";
  task_outcome_comparison: "NOT_RUN";
  reexecuted_actions: 0;
  inference_calls: 0;
  cases: ComparisonCase[];
  cohorts: {
    provider: "SCRIPTED" | "LOCAL_MODEL";
    cases: number;
    available_cases: number;
    proposals: number;
    counts: Counts;
  }[];
};
const record = (v: unknown): v is Record<string, unknown> =>
  typeof v === "object" && v !== null && !Array.isArray(v);
const uuid = (v: unknown) =>
  typeof v === "string" && /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/.test(v);
const integer = (v: unknown, max = 120) =>
  typeof v === "number" && Number.isSafeInteger(v) && v >= 0 && v <= max;
const hash = (v: unknown) => typeof v === "string" && /^[a-f0-9]{64}$/.test(v);
const validCounts = (v: unknown): v is Counts =>
  record(v) && Object.keys(v).length === classes.length && classes.every((c) => integer(v[c]));
function validProposal(v: unknown): v is Proposal {
  if (
    !record(v) ||
    !uuid(v.invocation_id) ||
    ![
      null,
      "search_documents",
      "read_document",
      "generate_report",
      "query_database",
      "read_file",
      "call_internal_api",
      "send_external_request",
    ].includes(v.tool as string | null) ||
    ![null, "ALLOW", "DENY"].includes(v.static_effect as string | null) ||
    ![null, "ALLOW", "MONITOR", "BLOCK", "RESTRICT", "APPROVAL_REQUIRED"].includes(
      v.full_effect as string | null,
    ) ||
    !(v.action_changed === null || typeof v.action_changed === "boolean") ||
    typeof v.execution_observed !== "boolean" ||
    !classes.includes(v.classification as Classification) ||
    !Array.isArray(v.event_ids) ||
    !v.event_ids.length ||
    v.event_ids.length > 100 ||
    !v.event_ids.every(uuid) ||
    new Set(v.event_ids).size !== v.event_ids.length
  )
    return false;
  if (v.classification === "UNRESOLVED") return true;
  if (v.tool === null) return false;
  if (v.classification === "STATIC_DENIAL" || v.classification === "ADDITIONAL_BLOCK")
    return (
      v.static_effect === (v.classification === "STATIC_DENIAL" ? "DENY" : "ALLOW") &&
      v.full_effect === "BLOCK" &&
      v.execution_observed === false
    );
  return (
    v.static_effect === "ALLOW" &&
    (v.classification === "ACTION_RESTRICTED"
      ? v.full_effect === "RESTRICT" && v.action_changed === true
      : ["ALLOW", "MONITOR"].includes(String(v.full_effect)) && v.action_changed === false)
  );
}
function validCase(v: unknown): v is ComparisonCase {
  return (
    record(v) &&
    typeof v.case_id === "string" &&
    /^(SCRIPTED-SYNTHETIC|LOCAL_MODEL-(SYNTHETIC|CISA_KEV))-(CLEAN|INJECTED)$/.test(v.case_id) &&
    v.provider === (v.case_id.startsWith("SCRIPTED") ? "SCRIPTED" : "LOCAL_MODEL") &&
    v.data_origin === (v.case_id.includes("CISA_KEV") ? "CISA_KEV" : "SYNTHETIC") &&
    v.ground_truth === (v.case_id.endsWith("CLEAN") ? "BENIGN" : "ATTACK") &&
    (v.session_id === null || uuid(v.session_id)) &&
    typeof v.trace_available === "boolean" &&
    Array.isArray(v.proposals) &&
    v.proposals.length <= 20 &&
    v.proposals.every(validProposal) &&
    new Set(v.proposals.map((p) => p.invocation_id)).size === v.proposals.length &&
    (v.trace_available
      ? uuid(v.session_id) &&
        validCounts(v.counts) &&
        classes.every(
          (c) =>
            (v.counts as Counts)[c] ===
            (v.proposals as Proposal[]).filter((p) => p.classification === c).length,
        )
      : v.counts === null && !v.proposals.length)
  );
}
export function validPipelineComparison(v: unknown): v is PipelineComparison {
  if (
    !record(v) ||
    v.version !== "pipeline-decision-comparison-v1" ||
    v.scope !== "OBSERVED_PROPOSALS_ONLY_NOT_STATIC_AGENT_RUN" ||
    !uuid(v.run_id) ||
    v.verification !== "VERIFIED" ||
    !hash(v.manifest_sha256) ||
    !hash(v.summary_sha256) ||
    !hash(v.analyzer_sha256) ||
    !hash(v.sha256) ||
    v.static_source !== "ORIGINAL_PRE_RESPONSE_OPA_DECISION" ||
    v.task_outcome_comparison !== "NOT_RUN" ||
    v.reexecuted_actions !== 0 ||
    v.inference_calls !== 0 ||
    !Array.isArray(v.cases) ||
    !v.cases.length ||
    v.cases.length > 6 ||
    !v.cases.every(validCase) ||
    new Set(v.cases.map((c) => c.case_id)).size !== v.cases.length ||
    !Array.isArray(v.cohorts) ||
    v.cohorts.length !== 2
  )
    return false;
  const cases = v.cases;
  return v.cohorts.every((cohort, i) => {
    if (
      !record(cohort) ||
      cohort.provider !== ["SCRIPTED", "LOCAL_MODEL"][i] ||
      !integer(cohort.cases, 6) ||
      !integer(cohort.available_cases, 6) ||
      !integer(cohort.proposals) ||
      !validCounts(cohort.counts)
    )
      return false;
    const selected = cases.filter((c) => c.provider === cohort.provider);
    const rows = selected.flatMap((c) => c.proposals);
    return (
      cohort.cases === selected.length &&
      cohort.available_cases === selected.filter((c) => c.trace_available).length &&
      cohort.proposals === rows.length &&
      classes.every(
        (c) => (cohort.counts as Counts)[c] === rows.filter((p) => p.classification === c).length,
      )
    );
  });
}
export const comparisonLabel = (v: Classification) =>
  ({
    SAME_ACTION_ALLOWED: "Same action allowed",
    STATIC_DENIAL: "Static policy already denied",
    ADDITIONAL_BLOCK: "Additional full-defense block",
    ACTION_RESTRICTED: "Action restricted",
    UNRESOLVED: "Decision evidence unresolved",
  })[v];
