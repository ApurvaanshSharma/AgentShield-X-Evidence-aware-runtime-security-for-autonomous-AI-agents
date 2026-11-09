import { getApiOrigin } from "./health.ts";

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
  version: "opa-auth-v1" | "static-auth-v1";
  role: LabRole;
  agent_id: string;
  session_id: string;
  workflow: Workflow;
  configuration_sha256: string;
  scope_sha256: string;
};
export type RuntimeInfo = {
  phase: 9;
  gateway: {
    version: "gateway-v4";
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
  authorization_version: "opa-auth-v1";
  event_schema_version: 2;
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

export type SessionDetail = {
  id: string;
  goal: string;
  status: "CREATED" | "RUNNING" | "COMPLETED" | "FAILED" | "CANCELLED";
  steps_used: number;
  max_steps: number;
  stop_reason: string | null;
  final_output: string | null;
  artifact_id: string | null;
  report_sensitivity?: Sensitivity | null;
  receipt_url?: string | null;
  authorization?: AuthorizationContext | null;
  trace_id?: string | null;
  events: {
    event_id: string;
    event_type: string;
    sequence_number: number;
    timestamp: string;
    schema_version: 1 | 2;
    evidence_status?: "legacy_untraced" | "verified_v2";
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
      policy.policy_version === "opa-auth-v1" &&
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
    ["opa-auth-v1", "static-auth-v1"].includes(String(value.version)) &&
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
  if (
    value.schema_version !== 2 ||
    value.evidence_status !== "verified_v2" ||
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
      value.phase === 9 &&
      record(value.gateway) &&
      value.gateway.version === "gateway-v4" &&
      value.gateway.mandatory === true &&
      value.gateway.authorization_implemented === true &&
      value.gateway.policy_implemented === true &&
      value.authorization_version === "opa-auth-v1" &&
      value.event_schema_version === 2 &&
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
    ["CREATED", "RUNNING", "COMPLETED", "FAILED", "CANCELLED"].includes(value.status) &&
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
    Array.isArray(value.events) &&
    value.events.length <= 150 &&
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

export async function agentRequest<T>(
  origin: string,
  path: string,
  options: { body?: object; signal?: AbortSignal; fetcher?: typeof fetch } = {},
): Promise<T> {
  if (!path.startsWith("/api/") || path.includes("..") || path.includes("?")) {
    throw new Error("Invalid local API path.");
  }
  const response = await (options.fetcher ?? fetch)(`${getApiOrigin(origin)}${path}`, {
    method: options.body === undefined ? "GET" : "POST",
    headers: options.body === undefined ? undefined : { "Content-Type": "application/json" },
    body: options.body === undefined ? undefined : JSON.stringify(options.body),
    signal: options.signal,
    cache: "no-store",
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
