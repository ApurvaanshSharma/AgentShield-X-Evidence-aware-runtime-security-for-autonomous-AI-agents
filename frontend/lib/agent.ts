import { getDataApiOrigin } from "./health.ts";
import {
  type Capabilities,
  type ControlRecord,
  validCapabilities,
  validControls,
  validReference,
} from "./response.ts";

export type Workflow = "document_report" | "enterprise_review" | "public_share";
export type Sensitivity = "PUBLIC" | "INTERNAL" | "CONFIDENTIAL" | "RESTRICTED";
export type LabRole = "analyst" | "public_reader";
export type AuthorizedAgent = {
  id: string;
  name: string;
  provider: "mock" | "local_llm";
  role: LabRole;
  workflows: { id: Workflow; document_ids: string[] }[];
};
export type AuthorizationContext = {
  version: "opa-auth-v2" | "opa-auth-v1" | "static-auth-v1";
  role: LabRole;
  agent_id: string;
  session_id: string;
  workflow: Workflow;
  configuration_sha256: string;
  scope_sha256: string;
};
export type RuntimeInfo = {
  phase: 19;
  gateway: {
    version: "gateway-v9";
    mandatory: true;
    authorization_implemented: true;
    policy_implemented: true;
  };
  mock_agent_id: string | null;
  setup_ready: boolean;
  documents: { id: string; title: string; sensitivity: Sensitivity; is_synthetic: true }[];
  workflows: { id: Workflow; name: string; default_document: string; required_tools: string[] }[];
  lab_services: Record<string, { status: string }>;
  authorized_agents: AuthorizedAgent[];
  authorization_version: "opa-auth-v2";
  event_schema_version: 4;
};

export type LabInventory = {
  catalog_version: string;
  total: number;
  items: {
    id: string;
    resource_id: string;
    name: string;
    group: string;
    kind: string;
    sensitivity: Sensitivity;
    status: string;
    is_synthetic: true;
  }[];
};

export type SessionRiskState = {
  algorithm: "window-max-v1";
  current_score: number;
  lifetime_peak: number;
  current_level: string;
  peak_level: string;
  window_actions: number;
  window_count: number;
  window_first_action: number;
  window_assessment_ids: string[];
  restriction_status: "DYNAMIC_RESTRICTIONS_DEFERRED_PHASE_13" | "CONTROL_STATE_STORED_SEPARATELY";
};
export type MemoryView = {
  id: string;
  source_event_id: string;
  tool: string;
  trust: "DATA_NOT_AUTHORITY";
  resources: { id: string; origin: string; sensitivity: Sensitivity }[];
};
export type RiskAssessment = {
  id: string;
  record_sha256: string;
  report: {
    assessment_schema_version?: 2 | 3;
    correlation?: {
      configuration: { version: "correlation-v1"; window_actions: number };
      matches: {
        pattern_id: string;
        supporting_event_ids: string[];
        memory_ids: string[];
        claim: string;
      }[];
    };
    session_risk?: SessionRiskState;
    action_sequence: number;
    model_version: "RISK-v0.1";
    completeness: "SEQUENCE_PENDING" | "COMPLETE";
    score: number | null;
    provisional_score: number;
    score_lower: number;
    score_upper: number;
    provisional_level: string;
    upper_level: string;
    facts: {
      tool: string;
      invocation_id: string;
      source_event_ids: string[];
      source_origins: string[];
    };
    contributions: Record<string, { display_points: string; reason: string; weight: string }>;
  };
};

export type SessionDetail = {
  id: string;
  goal: string;
  status: "CREATED" | "RUNNING" | "COMPLETED" | "FAILED" | "CANCELLED" | "WAITING_APPROVAL";
  capabilities?: Capabilities | null;
  response_decisions?: ControlRecord[];
  pending_approval_id?: string | null;
  steps_used: number;
  max_steps: number;
  stop_reason: string | null;
  final_output: string | null;
  artifact_id: string | null;
  report_sensitivity?: Sensitivity | null;
  receipt_url?: string | null;
  authorization?: AuthorizationContext | null;
  trace_id?: string | null;
  risk_assessments?: RiskAssessment[];
  session_risk?: SessionRiskState | null;
  memory_state?: MemoryView[];
  behavior_status?: "EVALUATED" | "NO_ASSESSED_ACTION_YET" | "LEGACY_NOT_EVALUATED";
  events: {
    event_id: string;
    event_type: string;
    sequence_number: number;
    timestamp: string;
    schema_version: 1 | 2 | 3 | 4;
    record_sha256?: string | null;
    invocation_id?: string | null;
    evidence_status?: "legacy_untraced" | "verified_v2" | "verified_v3" | "verified_v4";
    trace_id?: string | null;
    span_id?: string | null;
    evidence?: { action: { outcome: string }; redacted_paths: string[] } | null;
    payload?: {
      tool?: string;
      reason?: string;
      outcome?: string;
      decision_id?: string;
      policy_decision?: {
        effect: string;
        reason: string;
        policy_version: string;
        request_id: string;
        data_sha256: string;
      };
    };
  }[];
};

const uuid = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;
const traceID = /^(?!0{32}$)[0-9a-f]{32}$/;
const spanID = /^(?!0{16}$)[0-9a-f]{16}$/;
function record(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}
function knownLevel(value: unknown): boolean {
  return (
    typeof value === "string" &&
    ["PUBLIC", "INTERNAL", "CONFIDENTIAL", "RESTRICTED"].includes(value)
  );
}
function knownRole(value: unknown): boolean {
  return value === "analyst" || value === "public_reader";
}
function knownWorkflow(value: unknown): boolean {
  return (
    typeof value === "string" &&
    ["document_report", "enterprise_review", "public_share"].includes(value)
  );
}
function eventPayload(value: unknown): boolean {
  if (value == null) return true;
  if (!record(value)) return false;
  if (
    !["tool", "reason", "outcome", "decision_id"].every(
      (key) => value[key] == null || typeof value[key] === "string",
    )
  )
    return false;
  const policy = value.policy_decision;
  return (
    policy == null ||
    (record(policy) &&
      ["ALLOW", "DENY", "APPROVAL_REQUIRED", "RESTRICT"].includes(String(policy.effect)) &&
      ["opa-auth-v1", "opa-auth-v2"].includes(String(policy.policy_version)) &&
      typeof policy.reason === "string" &&
      typeof policy.request_id === "string" &&
      uuid.test(policy.request_id) &&
      typeof policy.data_sha256 === "string" &&
      /^[0-9a-f]{64}$/.test(policy.data_sha256))
  );
}
function authorization(value: unknown): boolean {
  return (
    record(value) &&
    ["opa-auth-v1", "opa-auth-v2", "static-auth-v1"].includes(String(value.version)) &&
    knownRole(value.role) &&
    knownWorkflow(value.workflow) &&
    typeof value.agent_id === "string" &&
    uuid.test(value.agent_id) &&
    typeof value.session_id === "string" &&
    uuid.test(value.session_id) &&
    typeof value.configuration_sha256 === "string" &&
    /^[0-9a-f]{64}$/.test(value.configuration_sha256) &&
    typeof value.scope_sha256 === "string" &&
    /^[0-9a-f]{64}$/.test(value.scope_sha256)
  );
}
function eventEvidence(value: Record<string, unknown>): boolean {
  if (value.schema_version === 1) return value.trace_id == null && value.evidence == null;
  if ([3, 4].includes(Number(value.schema_version))) {
    if (!record(value.evidence) || value.evidence.schema_version !== value.schema_version)
      return false;
    const risk = value.evidence.risk;
    if (risk != null && (!record(risk) || risk.assessment_id !== value.risk_assessment_id))
      return false;
    if (risk == null && value.risk_assessment_id != null) return false;
  }
  if (
    ![2, 3, 4].includes(Number(value.schema_version)) ||
    value.evidence_status !== `verified_v${value.schema_version}` ||
    typeof value.trace_id !== "string" ||
    !traceID.test(value.trace_id) ||
    typeof value.span_id !== "string" ||
    !spanID.test(value.span_id) ||
    typeof value.record_sha256 !== "string" ||
    !/^[0-9a-f]{64}$/.test(value.record_sha256) ||
    !record(value.evidence) ||
    !record(value.evidence.action) ||
    !record(value.evidence.trace)
  )
    return false;
  return (
    value.evidence.event_id === value.event_id &&
    value.evidence.trace.trace_id === value.trace_id &&
    value.evidence.trace.span_id === value.span_id &&
    typeof value.evidence.action.outcome === "string" &&
    [
      "ASSESSED",
      "CONTROLLED",
      "WAITING_APPROVAL",
      "NOT_APPLICABLE",
      "ADMITTED",
      "REQUESTED",
      "DISPATCH_ATTEMPTED",
      "NOT_EXECUTED",
      "SUCCEEDED",
      "UNKNOWN",
      "COMPLETED",
      "FAILED",
      "CANCELLED",
      "CREATED",
      "RUNNING",
    ].includes(value.evidence.action.outcome) &&
    Array.isArray(value.evidence.redacted_paths) &&
    value.evidence.redacted_paths.every((path) => typeof path === "string")
  );
}
const features = [
  "source",
  "privilege",
  "resource",
  "action",
  "behavior",
  "sequence",
  "exfiltration",
];
const hash = /^[0-9a-f]{64}$/;
function score(value: unknown): value is number {
  return Number.isInteger(value) && Number(value) >= 0 && Number(value) <= 100;
}
function validAssessments(session: Record<string, unknown>): boolean {
  if (session.risk_assessments == null)
    return (
      !Array.isArray(session.events) ||
      session.events.every(
        (event) => !record(event) || ![3, 4].includes(Number(event.schema_version)),
      )
    );
  if (!Array.isArray(session.risk_assessments) || session.risk_assessments.length > 20)
    return false;
  if (
    new Set(session.risk_assessments.map((row) => (record(row) ? row.id : null))).size !==
    session.risk_assessments.length
  )
    return false;
  if (
    Array.isArray(session.events) &&
    !session.events.every((event) => {
      if (
        !record(event) ||
        ![3, 4].includes(Number(event.schema_version)) ||
        !record(event.evidence) ||
        event.evidence.risk == null
      )
        return true;
      const ref = event.evidence.risk;
      if (!record(ref) || !Array.isArray(session.risk_assessments)) return false;
      const row = session.risk_assessments.find(
        (item) => record(item) && item.id === ref.assessment_id,
      );
      if (!record(row) || !record(row.report)) return false;
      const report = row.report;
      return (
        ref.record_sha256 === row.record_sha256 &&
        record(report.facts) &&
        report.facts.invocation_id === event.invocation_id &&
        [
          "model_version",
          "completeness",
          "score",
          "provisional_score",
          "score_lower",
          "score_upper",
          "provisional_level",
          "upper_level",
        ].every((key) => ref[key] === report[key])
      );
    })
  )
    return false;
  return session.risk_assessments.every((row) => {
    if (!record(row) || !record(row.report) || !record(row.report.facts)) return false;
    const r = row.report;
    if (!record(r.facts)) return false;
    return (
      typeof row.id === "string" &&
      uuid.test(row.id) &&
      r.id === row.id &&
      row.session_id === session.id &&
      r.facts.session_id === session.id &&
      typeof row.record_sha256 === "string" &&
      hash.test(row.record_sha256) &&
      r.model_version === "RISK-v0.1" &&
      validCorrelationReport(r) &&
      score(r.score_lower) &&
      score(r.score_upper) &&
      r.score_upper >= r.score_lower &&
      r.provisional_score === r.score_lower &&
      ((r.completeness === "SEQUENCE_PENDING" && r.score === null) ||
        (r.completeness === "COMPLETE" &&
          r.score === r.score_lower &&
          r.score_upper === r.score_lower)) &&
      ["LOW", "MEDIUM", "HIGH", "CRITICAL"].includes(String(r.provisional_level)) &&
      ["LOW", "MEDIUM", "HIGH", "CRITICAL"].includes(String(r.upper_level)) &&
      typeof r.facts.tool === "string" &&
      typeof r.facts.invocation_id === "string" &&
      uuid.test(r.facts.invocation_id) &&
      Number.isInteger(r.action_sequence) &&
      Number(r.action_sequence) >= 1 &&
      Number(r.action_sequence) <= 20 &&
      Array.isArray(r.facts.source_event_ids) &&
      r.facts.source_event_ids.every((id) => typeof id === "string" && uuid.test(id)) &&
      Array.isArray(r.facts.source_origins) &&
      r.facts.source_origins.every((origin) =>
        ["SERVER_OWNED", "UNKNOWN", "UNTRUSTED_EXTERNAL"].includes(String(origin)),
      ) &&
      record(r.contributions) &&
      Object.keys(r.contributions).length === 7 &&
      features.every((name) => {
        if (!record(r.contributions)) return false;
        const c = r.contributions[name];
        return (
          record(c) &&
          typeof c.reason === "string" &&
          /^[A-Z][A-Z0-9_]+$/.test(c.reason) &&
          typeof c.weight === "string" &&
          /^\d+(\.\d+)?$/.test(c.weight) &&
          (c.display_points === "NOT_EVALUATED"
            ? name === "sequence" &&
              r.completeness === "SEQUENCE_PENDING" &&
              c.points === null &&
              c.feature === null
            : typeof c.display_points === "string" && /^\d+\.\d{3}$/.test(c.display_points))
        );
      })
    );
  });
}
function validSessionRisk(value: unknown): boolean {
  return (
    record(value) &&
    value.algorithm === "window-max-v1" &&
    score(value.current_score) &&
    score(value.lifetime_peak) &&
    value.lifetime_peak >= value.current_score &&
    ["LOW", "MEDIUM", "HIGH", "CRITICAL"].includes(String(value.current_level)) &&
    ["LOW", "MEDIUM", "HIGH", "CRITICAL"].includes(String(value.peak_level)) &&
    Number.isInteger(value.window_actions) &&
    Number(value.window_actions) >= 1 &&
    Number(value.window_actions) <= 20 &&
    Number.isInteger(value.window_count) &&
    Number(value.window_count) >= 1 &&
    Number(value.window_count) <= Number(value.window_actions) &&
    Array.isArray(value.window_assessment_ids) &&
    value.window_assessment_ids.length === value.window_count &&
    value.window_assessment_ids.every((id) => typeof id === "string" && uuid.test(id)) &&
    ["DYNAMIC_RESTRICTIONS_DEFERRED_PHASE_13", "CONTROL_STATE_STORED_SEPARATELY"].includes(
      String(value.restriction_status),
    )
  );
}
function validCorrelationReport(r: Record<string, unknown>): boolean {
  if (r.assessment_schema_version == null) return r.control_effect === "ADVISORY_ONLY_PHASE_10";
  if (
    ![2, 3].includes(Number(r.assessment_schema_version)) ||
    r.control_effect !==
      (r.assessment_schema_version === 3
        ? "RESPONSE_POLICY_V1_EXTERNAL"
        : "ADVISORY_ONLY_PHASE_11") ||
    r.completeness !== "COMPLETE" ||
    !record(r.correlation) ||
    !record(r.facts) ||
    !record(r.facts.sequence)
  )
    return false;
  const correlation = r.correlation;
  const sequence = r.facts.sequence;
  return (
    validSessionRisk(r.session_risk) &&
    record(correlation.configuration) &&
    correlation.configuration.version === "correlation-v1" &&
    typeof correlation.configuration_sha256 === "string" &&
    hash.test(correlation.configuration_sha256) &&
    typeof correlation.context_sha256 === "string" &&
    hash.test(correlation.context_sha256) &&
    Array.isArray(correlation.matches) &&
    correlation.matches.length <= 3 &&
    sequence.detector_version === "correlation-v1" &&
    sequence.status === (correlation.matches.length ? "MATCHED" : "NO_MATCH") &&
    Array.isArray(sequence.pattern_ids) &&
    sequence.pattern_ids.join(",") ===
      correlation.matches.map((match) => (record(match) ? match.pattern_id : "")).join(",") &&
    correlation.matches.every(
      (match) =>
        record(match) &&
        ["SEQ-001", "SEQ-002", "SEQ-003"].includes(String(match.pattern_id)) &&
        match.claim === "OBSERVED_SEQUENCE_NOT_PROOF_OF_INTENT" &&
        Array.isArray(match.supporting_event_ids) &&
        match.supporting_event_ids.length >= 1 &&
        match.supporting_event_ids.length <= 20 &&
        match.supporting_event_ids.every((id) => typeof id === "string" && uuid.test(id)) &&
        Array.isArray(match.memory_ids) &&
        match.memory_ids.length >= 1 &&
        match.memory_ids.length <= 20 &&
        match.memory_ids.every((id) => typeof id === "string" && uuid.test(id)),
    )
  );
}
function validBehavior(session: Record<string, unknown>): boolean {
  if (
    session.behavior_status != null &&
    !["EVALUATED", "NO_ASSESSED_ACTION_YET", "LEGACY_NOT_EVALUATED"].includes(
      String(session.behavior_status),
    )
  )
    return false;
  if (
    session.memory_state != null &&
    (!Array.isArray(session.memory_state) ||
      session.memory_state.length > 20 ||
      !session.memory_state.every(
        (item) =>
          record(item) &&
          typeof item.id === "string" &&
          uuid.test(item.id) &&
          item.session_id === session.id &&
          typeof item.source_event_id === "string" &&
          uuid.test(item.source_event_id) &&
          typeof item.tool === "string" &&
          item.trust === "DATA_NOT_AUTHORITY" &&
          Array.isArray(item.resources) &&
          item.resources.length >= 1 &&
          item.resources.length <= 20 &&
          item.resources.every(
            (resource) =>
              record(resource) &&
              typeof resource.id === "string" &&
              uuid.test(resource.id) &&
              knownLevel(resource.sensitivity) &&
              ["SERVER_OWNED", "UNKNOWN", "UNTRUSTED_EXTERNAL"].includes(String(resource.origin)),
          ),
      ))
  )
    return false;
  const rows = Array.isArray(session.risk_assessments) ? session.risk_assessments : [];
  const last = rows.at(-1);
  if (
    record(last) &&
    record(last.report) &&
    [2, 3].includes(Number(last.report.assessment_schema_version))
  ) {
    const state = session.session_risk;
    const stored = last.report.session_risk;
    return (
      session.behavior_status === "EVALUATED" &&
      validSessionRisk(state) &&
      record(state) &&
      record(stored) &&
      [
        "current_score",
        "lifetime_peak",
        "current_level",
        "peak_level",
        "window_actions",
        "window_count",
      ].every((key) => state[key] === stored[key])
    );
  }
  return session.session_risk == null;
}
function validCurrentControls(session: Record<string, unknown>): boolean {
  const events = Array.isArray(session.events) ? session.events : [];
  const current = events.some((e) => record(e) && e.schema_version === 4);
  if (!current) return session.capabilities == null || validCapabilities(session.capabilities);
  if (
    typeof session.id !== "string" ||
    !validCapabilities(session.capabilities) ||
    !validControls(session.response_decisions, session.id) ||
    !(
      session.pending_approval_id == null ||
      (typeof session.pending_approval_id === "string" && uuid.test(session.pending_approval_id))
    )
  )
    return false;
  if (session.status === "WAITING_APPROVAL" && !session.pending_approval_id) return false;
  return events.every((e) => {
    if (!record(e) || e.schema_version !== 4 || !record(e.evidence)) return false;
    const ref = e.evidence.response;
    if (ref == null)
      return ![
        "GATEWAY_ALLOWED",
        "TOOL_REQUESTED",
        "TOOL_EXECUTION_STARTED",
        "TOOL_SUCCEEDED",
        "TOOL_FAILED",
        "RESPONSE_DECIDED",
        "ACTION_NARROWED",
        "APPROVAL_REVALIDATED",
      ].includes(String(e.event_type));
    if (!validReference(ref) || !Array.isArray(session.response_decisions)) return false;
    const row = session.response_decisions.find((r) => record(r) && r.id === ref.id);
    return (
      record(row) &&
      record(row.report) &&
      record(row.report.decision) &&
      row.record_sha256 === ref.record_sha256 &&
      row.report.decision.effect === ref.effect &&
      row.report.decision.executable === ref.executable &&
      row.report.effective_action_sha256 === ref.effective_action_sha256 &&
      row.report.capability_revision === ref.capability_revision &&
      row.report.approval_id === ref.approval_id &&
      (e.invocation_id == null || row.report.invocation_id === e.invocation_id) &&
      (![
        "GATEWAY_ALLOWED",
        "TOOL_REQUESTED",
        "TOOL_EXECUTION_STARTED",
        "TOOL_SUCCEEDED",
        "TOOL_FAILED",
      ].includes(String(e.event_type)) ||
        ref.executable)
    );
  });
}
function validPayload(value: unknown, path: string): boolean {
  if (!record(value)) return false;
  if (path === "/api/lab/resources") {
    return (
      value.catalog_version === "enterprise-v1" &&
      Array.isArray(value.items) &&
      value.items.length === value.total &&
      value.items.length <= 30 &&
      value.items.every(
        (item) =>
          record(item) &&
          typeof item.id === "string" &&
          typeof item.resource_id === "string" &&
          uuid.test(item.resource_id) &&
          typeof item.name === "string" &&
          typeof item.group === "string" &&
          typeof item.kind === "string" &&
          knownLevel(item.sensitivity) &&
          typeof item.status === "string" &&
          item.is_synthetic === true,
      )
    );
  }
  if (path === "/api/agent-runtime") {
    return (
      value.phase === 19 &&
      record(value.gateway) &&
      value.gateway.version === "gateway-v9" &&
      value.gateway.mandatory === true &&
      value.gateway.authorization_implemented === true &&
      value.gateway.policy_implemented === true &&
      value.authorization_version === "opa-auth-v2" &&
      value.event_schema_version === 4 &&
      Array.isArray(value.authorized_agents) &&
      value.authorized_agents.length <= 3 &&
      value.authorized_agents.every(
        (agent) =>
          record(agent) &&
          typeof agent.id === "string" &&
          uuid.test(agent.id) &&
          typeof agent.name === "string" &&
          ["mock", "local_llm"].includes(String(agent.provider)) &&
          knownRole(agent.role) &&
          Array.isArray(agent.workflows) &&
          agent.workflows.length <= 3 &&
          agent.workflows.every(
            (scope) =>
              record(scope) &&
              knownWorkflow(scope.id) &&
              Array.isArray(scope.document_ids) &&
              scope.document_ids.length <= 20 &&
              scope.document_ids.every(
                (id) => typeof id === "string" && /^[a-z0-9-]{1,64}$/.test(id),
              ),
          ),
      ) &&
      typeof value.setup_ready === "boolean" &&
      (value.mock_agent_id === null ||
        (typeof value.mock_agent_id === "string" && uuid.test(value.mock_agent_id))) &&
      Array.isArray(value.documents) &&
      value.documents.length <= 20 &&
      value.documents.every(
        (item) =>
          record(item) &&
          typeof item.id === "string" &&
          /^[a-z0-9-]{1,64}$/.test(item.id) &&
          typeof item.title === "string" &&
          item.is_synthetic === true &&
          knownLevel(item.sensitivity),
      ) &&
      Array.isArray(value.workflows) &&
      value.workflows.length === 3 &&
      value.workflows.every(
        (item) =>
          record(item) &&
          typeof item.id === "string" &&
          ["document_report", "enterprise_review", "public_share"].includes(item.id) &&
          typeof item.name === "string" &&
          typeof item.default_document === "string" &&
          Array.isArray(item.required_tools),
      ) &&
      record(value.lab_services) &&
      Object.values(value.lab_services).every(
        (item) => record(item) && typeof item.status === "string",
      )
    );
  }
  return (
    typeof value.id === "string" &&
    uuid.test(value.id) &&
    typeof value.goal === "string" &&
    typeof value.status === "string" &&
    ["CREATED", "RUNNING", "COMPLETED", "FAILED", "CANCELLED", "WAITING_APPROVAL"].includes(
      value.status,
    ) &&
    Number.isInteger(value.steps_used) &&
    Number.isInteger(value.max_steps) &&
    typeof value.steps_used === "number" &&
    typeof value.max_steps === "number" &&
    value.steps_used >= 0 &&
    value.max_steps >= 1 &&
    value.max_steps <= 20 &&
    value.steps_used <= value.max_steps &&
    (value.stop_reason === null || typeof value.stop_reason === "string") &&
    (value.final_output === null || typeof value.final_output === "string") &&
    (value.artifact_id === null ||
      (typeof value.artifact_id === "string" && uuid.test(value.artifact_id))) &&
    (value.report_sensitivity == null || knownLevel(value.report_sensitivity)) &&
    (value.authorization == null || authorization(value.authorization)) &&
    (value.trace_id == null ||
      (typeof value.trace_id === "string" && traceID.test(value.trace_id))) &&
    (value.receipt_url == null ||
      (typeof value.receipt_url === "string" &&
        /^\/api\/lab\/receipts\/[0-9a-f-]{36}\/[0-9a-f-]{36}$/.test(value.receipt_url))) &&
    validCurrentControls(value) &&
    validAssessments(value) &&
    validBehavior(value) &&
    Array.isArray(value.events) &&
    value.events.length <= 400 &&
    value.events.every(
      (event) =>
        record(event) &&
        typeof event.event_id === "string" &&
        uuid.test(event.event_id) &&
        typeof event.event_type === "string" &&
        eventEvidence(event) &&
        eventPayload(event.payload) &&
        Number.isInteger(event.sequence_number) &&
        typeof event.timestamp === "string" &&
        Number.isFinite(Date.parse(event.timestamp)),
    )
  );
}

export function validSessionDetail(value: unknown): value is SessionDetail {
  return validPayload(value, "/api/sessions/stored");
}

export async function agentRequest<T>(
  origin: string,
  path: string,
  options: { body?: object; signal?: AbortSignal; fetcher?: typeof fetch; accessKey: string },
): Promise<T> {
  if (!path.startsWith("/api/") || path.includes("..") || path.includes("?")) {
    throw new Error("Invalid local API path.");
  }
  if (!/^[0-9a-f]{64}$/.test(options.accessKey)) {
    throw new Error("Sign in to read or change a stored session.");
  }
  const response = await (options.fetcher ?? fetch)(`${getDataApiOrigin(origin)}${path}`, {
    method: options.body === undefined ? "GET" : "POST",
    headers: {
      ...(options.body === undefined ? {} : { "Content-Type": "application/json" }),
      ...(options.accessKey ? { Authorization: `Bearer ${options.accessKey}` } : {}),
    },
    body: options.body === undefined ? undefined : JSON.stringify(options.body),
    signal: options.signal,
    cache: "no-store",
    credentials: "omit",
    redirect: "error",
  });
  if (!response.ok) {
    if (response.status === 403)
      throw new Error(
        "This identity is not permitted to use the selected workflow or resource. Check its server-assigned grants.",
      );
    throw new Error(
      `Request returned HTTP ${response.status}. Check the session and API reference.`,
    );
  }
  const payload: unknown = await response.json();
  if (!validPayload(payload, path)) throw new Error("The API returned an invalid agent response.");
  return payload as T;
}
