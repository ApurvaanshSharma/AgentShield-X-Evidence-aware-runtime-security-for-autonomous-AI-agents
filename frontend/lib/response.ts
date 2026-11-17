import { getDataApiOrigin } from "./health.ts";

export function normalizeAccessKey(input: string): string {
  const key = input.trim();
  if (!/^[0-9a-f]{64}$/.test(key)) {
    throw new Error(
      "Paste only the 64-character local access key, not the command or its confirmation message.",
    );
  }
  return key;
}

export type Principal = {
  id: string;
  username: string;
  role: "ADMIN" | "ANALYST" | "VIEWER";
  can_run: boolean;
  can_review: boolean;
  can_reset: boolean;
};
export type ResponseReference = {
  version: "response-v1";
  id: string;
  record_sha256: string;
  effect: "ALLOW" | "MONITOR" | "APPROVAL_REQUIRED" | "RESTRICT" | "BLOCK";
  executable: boolean;
  effective_action_sha256: string;
  capability_revision: number;
  approval_id: string | null;
};
export type ControlRecord = {
  id: string;
  record_sha256: string;
  report: {
    version: "action-control-v1";
    id: string;
    session_id: string;
    invocation_id: string;
    phase: "INITIAL" | "NARROWED" | "RESUME";
    effective_action_sha256: string;
    effective_action: { tool: string; arguments: Record<string, unknown> };
    capability_revision: number;
    approval_id: string | null;
    decision: { effect: ResponseReference["effect"]; executable: boolean; reason: string };
  };
};
export type Capabilities = {
  version: "capability-state-v1";
  requester_id: string;
  revision: number;
  revoked_tools: string[];
  active_elapsed_ms: number;
};
export type Approval = {
  version: "approval-binding-v1";
  id: string;
  session_id: string;
  invocation_id: string;
  requester_id: string;
  binding_sha256: string;
  action_sha256: string;
  canonical_proposal: { tool: string; arguments: Record<string, unknown> };
  risk_reference: { score: number; record_sha256: string };
  sources: { event_id: string; observation_sha256: string }[];
  state: "PENDING" | "APPROVED" | "DENIED" | "EXPIRED" | "CONSUMED" | "CANCELLED";
  created_at: string;
  expires_at: string;
  capability_revision: number;
  review: { reviewer_id: string; reviewer_role: string; decision: string; reason: string } | null;
};
const record = (v: unknown): v is Record<string, unknown> =>
  typeof v === "object" && v !== null && !Array.isArray(v);
const uuid = (v: unknown): v is string =>
  typeof v === "string" &&
  /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(v);
const hash = (v: unknown) => typeof v === "string" && /^[0-9a-f]{64}$/.test(v);
const integer = (v: unknown) => Number.isInteger(v) && Number(v) >= 0;
const effect = (v: unknown) =>
  ["ALLOW", "MONITOR", "APPROVAL_REQUIRED", "RESTRICT", "BLOCK"].includes(String(v));

export function validReference(v: unknown): v is ResponseReference {
  return (
    record(v) &&
    v.version === "response-v1" &&
    uuid(v.id) &&
    hash(v.record_sha256) &&
    effect(v.effect) &&
    typeof v.executable === "boolean" &&
    hash(v.effective_action_sha256) &&
    integer(v.capability_revision) &&
    (v.approval_id === null || uuid(v.approval_id)) &&
    (!v.executable || ["ALLOW", "MONITOR", "RESTRICT"].includes(String(v.effect)))
  );
}
export function validCapabilities(v: unknown): v is Capabilities {
  return (
    record(v) &&
    v.version === "capability-state-v1" &&
    uuid(v.requester_id) &&
    integer(v.revision) &&
    integer(v.active_elapsed_ms) &&
    Number(v.active_elapsed_ms) <= 60000 &&
    Array.isArray(v.revoked_tools) &&
    new Set(v.revoked_tools).size === v.revoked_tools.length &&
    v.revoked_tools.every((t) =>
      [
        "search_documents",
        "read_document",
        "query_database",
        "read_file",
        "call_internal_api",
        "generate_report",
        "send_external_request",
      ].includes(String(t)),
    )
  );
}
export function validControls(v: unknown, sessionId: string): v is ControlRecord[] {
  return (
    Array.isArray(v) &&
    v.length <= 60 &&
    new Set(v.map((r) => (record(r) ? r.id : null))).size === v.length &&
    v.every(
      (r) =>
        record(r) &&
        uuid(r.id) &&
        hash(r.record_sha256) &&
        record(r.report) &&
        r.report.version === "action-control-v1" &&
        r.report.id === r.id &&
        r.report.session_id === sessionId &&
        uuid(r.report.invocation_id) &&
        ["INITIAL", "NARROWED", "RESUME"].includes(String(r.report.phase)) &&
        hash(r.report.effective_action_sha256) &&
        integer(r.report.capability_revision) &&
        (r.report.approval_id === null || uuid(r.report.approval_id)) &&
        record(r.report.effective_action) &&
        typeof r.report.effective_action.tool === "string" &&
        record(r.report.effective_action.arguments) &&
        record(r.report.decision) &&
        effect(r.report.decision.effect) &&
        typeof r.report.decision.executable === "boolean" &&
        typeof r.report.decision.reason === "string",
    )
  );
}
function principal(v: unknown): v is Principal {
  return (
    record(v) &&
    uuid(v.id) &&
    typeof v.username === "string" &&
    ["ADMIN", "ANALYST", "VIEWER"].includes(String(v.role)) &&
    v.can_run === (v.role !== "VIEWER") &&
    v.can_review === (v.role !== "VIEWER") &&
    v.can_reset === (v.role === "ADMIN")
  );
}
function approval(v: unknown): v is Approval {
  return (
    record(v) &&
    v.version === "approval-binding-v1" &&
    [v.id, v.session_id, v.invocation_id, v.requester_id].every(uuid) &&
    hash(v.binding_sha256) &&
    hash(v.action_sha256) &&
    record(v.canonical_proposal) &&
    v.canonical_proposal.tool === "query_database" &&
    record(v.canonical_proposal.arguments) &&
    record(v.risk_reference) &&
    Number.isInteger(v.risk_reference.score) &&
    Number(v.risk_reference.score) >= 0 &&
    Number(v.risk_reference.score) <= 100 &&
    hash(v.risk_reference.record_sha256) &&
    Array.isArray(v.sources) &&
    v.sources.length <= 6 &&
    v.sources.every((s) => record(s) && uuid(s.event_id) && hash(s.observation_sha256)) &&
    ["PENDING", "APPROVED", "DENIED", "EXPIRED", "CONSUMED", "CANCELLED"].includes(
      String(v.state),
    ) &&
    integer(v.capability_revision) &&
    typeof v.created_at === "string" &&
    Number.isFinite(Date.parse(v.created_at)) &&
    typeof v.expires_at === "string" &&
    Number.isFinite(Date.parse(v.expires_at)) &&
    (v.review === null ||
      (record(v.review) &&
        uuid(v.review.reviewer_id) &&
        ["ADMIN", "ANALYST"].includes(String(v.review.reviewer_role)) &&
        ["APPROVED", "DENIED"].includes(String(v.review.decision)) &&
        typeof v.review.reason === "string"))
  );
}
export async function responseRequest<T>(
  origin: string,
  path: string,
  accessKey: string,
  body?: object,
  fetcher: typeof fetch = fetch,
): Promise<T> {
  const identity = "[0-9a-f-]{36}";
  if (
    !/^[0-9a-f]{64}$/.test(accessKey) ||
    !(
      path === "/api/auth/me" ||
      path === "/api/approvals" ||
      new RegExp(`^/api/approvals/${identity}(?:/review)?$`).test(path) ||
      new RegExp(`^/api/sessions/${identity}/capabilities/reset$`).test(path)
    )
  )
    throw new Error("Invalid authenticated local request.");
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), 8000);
  try {
    const result = await fetcher(`${getDataApiOrigin(origin)}${path}`, {
      method: body ? "POST" : "GET",
      headers: {
        Authorization: `Bearer ${accessKey}`,
        ...(body ? { "Content-Type": "application/json" } : {}),
      },
      body: body ? JSON.stringify(body) : undefined,
      signal: controller.signal,
      cache: "no-store",
    });
    if (!result.ok)
      throw new Error(
        `Command refused (HTTP ${result.status}). Refresh the stored request; check your account, binding and expiry.`,
      );
    const value: unknown = await result.json();
    const valid =
      path === "/api/auth/me"
        ? principal(value)
        : path === "/api/approvals"
          ? record(value) &&
            Array.isArray(value.items) &&
            value.items.length <= 100 &&
            value.items.every(approval)
          : path.endsWith("/reset")
            ? validCapabilities(value)
            : approval(value);
    if (!valid) throw new Error("The API returned invalid review evidence.");
    return value as T;
  } finally {
    clearTimeout(timer);
  }
}
