import { getDataApiOrigin } from "./health.ts";

export type EvidenceNode = {
  id: string;
  kind: string;
  entity_id: string;
  session_id: string;
  label: string;
  sequence_number?: number;
  [key: string]: unknown;
};
export type EvidenceEdge = {
  id: string;
  source: string;
  target: string;
  relationship: string;
  basis: string;
  confidence: "RECORDED";
  timestamp: string;
  event_id: string;
  session_id: string;
};
export type EvidenceGraph = {
  status: "ready" | "catching_up" | "degraded";
  session_id: string;
  generation: number | null;
  authoritative: false;
  nodes: EvidenceNode[];
  edges: EvidenceEdge[];
  absence_reasons: string[];
};
export type Finding = {
  invocation_id: string;
  id: string;
  session_id: string;
  trigger_event_id: string;
  trigger_timestamp: string;
  recorded_at: string;
  capture_basis: string;
  patterns: { pattern_id: string; supporting_event_ids: string[] }[];
  score: number;
  level: string;
  claim: "OBSERVED_SEQUENCE_NOT_PROOF_OF_INTENT";
};
export type Reconstruction = Finding & {
  authoritative_source: "POSTGRESQL";
  outcome: string;
  canonical_proposal: unknown;
  policy: { effect: string; reason: string; policy_version: string } | null;
  timeline: { event_id: string; sequence_number: number; event_type: string; timestamp: string }[];
  absence_reasons: string[];
  recommended_response: string;
};

const uuid = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/;
const record = (v: unknown): v is Record<string, unknown> => typeof v === "object" && v !== null;
const id = (v: unknown) => typeof v === "string" && uuid.test(v);
const text = (v: unknown) => typeof v === "string" && v.length <= 1024;
function finding(v: unknown): boolean {
  return (
    record(v) &&
    id(v.id) &&
    id(v.session_id) &&
    id(v.trigger_event_id) &&
    id(v.invocation_id) &&
    v.claim === "OBSERVED_SEQUENCE_NOT_PROOF_OF_INTENT" &&
    ["RECORDED_AT_ASSESSMENT", "RECONSTRUCTED_FROM_RECORDED_MATCH"].includes(
      String(v.capture_basis),
    ) &&
    ["LOW", "MEDIUM", "HIGH", "CRITICAL"].includes(String(v.level)) &&
    typeof v.trigger_timestamp === "string" &&
    Number.isFinite(Date.parse(v.trigger_timestamp)) &&
    typeof v.recorded_at === "string" &&
    Number.isFinite(Date.parse(v.recorded_at)) &&
    Number.isInteger(v.score) &&
    Number(v.score) >= 0 &&
    Number(v.score) <= 100 &&
    Array.isArray(v.patterns) &&
    v.patterns.length <= 3 &&
    v.patterns.length > 0 &&
    v.patterns.every(
      (p) =>
        record(p) &&
        ["SEQ-001", "SEQ-002", "SEQ-003"].includes(String(p.pattern_id)) &&
        Array.isArray(p.supporting_event_ids) &&
        p.supporting_event_ids.every(id),
    )
  );
}

export function validGraph(v: unknown): v is EvidenceGraph {
  if (
    !record(v) ||
    !id(v.session_id) ||
    v.authoritative !== false ||
    !(
      v.generation === null ||
      (Number.isInteger(v.generation) && Number(v.generation) >= 1 && Number(v.generation) <= 100)
    ) ||
    !["ready", "catching_up", "degraded"].includes(String(v.status)) ||
    !Array.isArray(v.nodes) ||
    v.nodes.length > 2000 ||
    !Array.isArray(v.edges) ||
    v.edges.length > 6000 ||
    !Array.isArray(v.absence_reasons) ||
    !v.absence_reasons.every(text)
  )
    return false;
  if (v.status === "degraded" && (v.nodes.length > 0 || v.edges.length > 0)) return false;
  const nodes = new Set(v.nodes.map((n) => (record(n) ? n.id : null)));
  return (
    nodes.size === v.nodes.length &&
    v.nodes.every(
      (n) =>
        record(n) && text(n.id) && text(n.kind) && text(n.label) && n.session_id === v.session_id,
    ) &&
    new Set(v.edges.map((e) => (record(e) ? e.id : null))).size === v.edges.length &&
    v.edges.every(
      (e) =>
        record(e) &&
        text(e.id) &&
        nodes.has(e.source) &&
        nodes.has(e.target) &&
        e.session_id === v.session_id &&
        id(e.event_id) &&
        e.confidence === "RECORDED" &&
        text(e.basis) &&
        text(e.relationship) &&
        typeof e.timestamp === "string" &&
        Number.isFinite(Date.parse(e.timestamp)),
    )
  );
}

export async function evidenceRequest<T>(
  origin: string,
  path: string,
  signal?: AbortSignal,
  fetcher = fetch,
  accessKey = "",
): Promise<T> {
  const match = /^\/api\/sessions\/([0-9a-f-]{36})\/graph$/.exec(path);
  const incident = /^\/api\/incidents\/([0-9a-f-]{36})$/.exec(path);
  const list = /^\/api\/incidents(?:\?session_id=([0-9a-f-]{36}))?$/.exec(path);
  if (
    (!match && !incident && !list) ||
    [match?.[1], incident?.[1], list?.[1]].some((v) => v !== undefined && !uuid.test(v))
  )
    throw new Error("Invalid evidence path.");
  const response = await fetcher(`${getDataApiOrigin(origin)}${path}`, {
    signal,
    cache: "no-store",
    credentials: "omit",
    redirect: "error",
    headers: accessKey ? { Authorization: `Bearer ${accessKey}` } : {},
  });
  if (!response.ok) throw new Error("Evidence is unavailable. Check database and graph health.");
  const value: unknown = await response.json();
  const valid = match
    ? validGraph(value) && value.session_id === match[1]
    : incident
      ? finding(value) &&
        record(value) &&
        value.id === incident[1] &&
        value.authoritative_source === "POSTGRESQL" &&
        Array.isArray(value.timeline) &&
        value.timeline.length <= 150 &&
        value.timeline.every((e) => record(e) && id(e.event_id) && text(e.event_type))
      : record(value) &&
        Array.isArray(value.items) &&
        value.items.length <= 100 &&
        value.items.every(
          (v) => finding(v) && record(v) && (!list?.[1] || v.session_id === list[1]),
        );
  if (!valid) throw new Error("The API returned invalid evidence.");
  return value as T;
}
