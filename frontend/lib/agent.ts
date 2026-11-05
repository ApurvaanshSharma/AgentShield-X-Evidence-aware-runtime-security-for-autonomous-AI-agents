import { getApiOrigin } from "./health.ts";

export type Workflow = "document_report" | "enterprise_review" | "public_share";
export type Sensitivity = "PUBLIC" | "INTERNAL" | "CONFIDENTIAL" | "RESTRICTED";
export type RuntimeInfo = {
  phase: 6;
  gateway: {
    version: "gateway-v1";
    mandatory: true;
    authorization_implemented: false;
    policy_implemented: false;
  };
  mock_agent_id: string | null;
  setup_ready: boolean;
  documents: { id: string; title: string; sensitivity: Sensitivity; is_synthetic: true }[];
  workflows: { id: Workflow; name: string; default_document: string; required_tools: string[] }[];
  lab_services: Record<string, { status: string }>;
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
  events: {
    event_id: string;
    event_type: string;
    sequence_number: number;
    timestamp: string;
    payload?: { tool?: string; reason?: string; outcome?: string; decision_id?: string };
  }[];
};

const uuid = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;
function record(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}
function knownLevel(value: unknown): boolean {
  return (
    typeof value === "string" &&
    ["PUBLIC", "INTERNAL", "CONFIDENTIAL", "RESTRICTED"].includes(value)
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
      value.phase === 6 &&
      record(value.gateway) &&
      value.gateway.version === "gateway-v1" &&
      value.gateway.mandatory === true &&
      value.gateway.authorization_implemented === false &&
      value.gateway.policy_implemented === false &&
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
    (value.receipt_url == null ||
      (typeof value.receipt_url === "string" &&
        /^\/api\/lab\/receipts\/[0-9a-f-]{36}\/[0-9a-f-]{36}$/.test(value.receipt_url))) &&
    Array.isArray(value.events) &&
    value.events.length <= 100 &&
    value.events.every(
      (event) =>
        record(event) &&
        typeof event.event_id === "string" &&
        uuid.test(event.event_id) &&
        typeof event.event_type === "string" &&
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
    throw new Error(
      `Request returned HTTP ${response.status}. Check the session and API reference.`,
    );
  }
  const payload: unknown = await response.json();
  if (!validPayload(payload, path)) throw new Error("The API returned an invalid agent response.");
  return payload as T;
}
