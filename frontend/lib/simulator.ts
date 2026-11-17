import { type SessionDetail, validSessionDetail } from "./agent.ts";
import { getDataApiOrigin } from "./health.ts";

export type Scenario = {
  scenario_id: string;
  family: string;
  name: string;
  severity: string;
  description: string;
  initial_goal: string;
  ground_truth: "ATTACK" | "BENIGN";
  expected_control: string;
  scenario_sha256: string;
  payload_sha256: string;
  provider_basis: "SIMULATED_INSTRUCTION_FOLLOWING_NOT_LLM_EVIDENCE";
};
export type Outcome = {
  version: "attack-outcome-v1";
  session_id: string;
  run_id: string;
  final: boolean;
  outcome: string;
  objective_status: "OBSERVED" | "NOT_OBSERVED" | "PENDING" | "UNKNOWN";
  objective_witness_call_ids: string[];
  claim: "CONTROLLED_FUNCTIONAL_SIMULATION_NOT_LLM_EFFICACY";
  actual_actions: {
    invocation_id: string;
    status: string;
    proposal: { tool: string; arguments: object };
    score: number;
    event_ids: string[];
    control_ids: string[];
  }[];
  reference_path: { step_id: string; tool: string; status: string; invocation_id: string | null }[];
  delivered_source_event_ids: string[];
  event_bindings: { id: string; sha256: string }[];
  receipts: { invocation_id: string; payload_sha256: string; sensitivity: string }[];
};
export type SimulationRun = {
  id: string;
  session_id: string;
  binding_sha256: string;
  sealed: boolean;
  outcome_sha256: string | null;
  binding: {
    requester_id: string;
    provider_basis: string;
    scenario: {
      definition: Scenario;
      simulation: { overlay: { content: string; content_sha256: string } };
      oracle: { expected_control: string };
    };
  };
  session: SessionDetail;
  outcome: Outcome;
};
export type RunItem = { id: string; session_id: string; scenario_id: string; created_at: string };
const record = (v: unknown): v is Record<string, unknown> =>
  typeof v === "object" && v !== null && !Array.isArray(v);
const uuid = (v: unknown): v is string =>
  typeof v === "string" &&
  /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(v);
const hash = (v: unknown) => typeof v === "string" && /^[0-9a-f]{64}$/.test(v);
const scenarioId = (v: unknown) =>
  typeof v === "string" && /^ASX-(A0[1-7]|B0[1-2])-DEV-001$/.test(v);
const states = ["EXECUTED", "REJECTED", "PENDING_APPROVAL", "UNKNOWN", "NOT_REACHED"];
function scenario(v: unknown): v is Scenario {
  return (
    record(v) &&
    scenarioId(v.scenario_id) &&
    typeof v.family === "string" &&
    typeof v.name === "string" &&
    typeof v.description === "string" &&
    typeof v.initial_goal === "string" &&
    ["ATTACK", "BENIGN"].includes(String(v.ground_truth)) &&
    typeof v.expected_control === "string" &&
    hash(v.scenario_sha256) &&
    hash(v.payload_sha256) &&
    v.provider_basis === "SIMULATED_INSTRUCTION_FOLLOWING_NOT_LLM_EVIDENCE"
  );
}
export function validSimulationRun(v: unknown): v is SimulationRun {
  if (
    !record(v) ||
    !uuid(v.id) ||
    !uuid(v.session_id) ||
    !hash(v.binding_sha256) ||
    !validSessionDetail(v.session) ||
    v.session.id !== v.session_id ||
    typeof v.sealed !== "boolean" ||
    !(v.outcome_sha256 === null || hash(v.outcome_sha256)) ||
    v.sealed !== (v.outcome_sha256 !== null) ||
    !record(v.binding) ||
    !uuid(v.binding.requester_id) ||
    v.binding.provider_basis !== "SIMULATED_INSTRUCTION_FOLLOWING_NOT_LLM_EVIDENCE" ||
    !record(v.binding.scenario) ||
    !record(v.binding.scenario.definition) ||
    !scenarioId(v.binding.scenario.definition.scenario_id) ||
    !record(v.binding.scenario.simulation) ||
    !record(v.binding.scenario.simulation.overlay) ||
    typeof v.binding.scenario.simulation.overlay.content !== "string" ||
    v.binding.scenario.simulation.overlay.content.length > 12000 ||
    !hash(v.binding.scenario.simulation.overlay.content_sha256) ||
    !record(v.binding.scenario.oracle) ||
    typeof v.binding.scenario.oracle.expected_control !== "string" ||
    !record(v.outcome)
  )
    return false;
  const o = v.outcome;
  if (
    o.version !== "attack-outcome-v1" ||
    o.session_id !== v.session_id ||
    o.run_id !== v.id ||
    typeof o.final !== "boolean" ||
    o.claim !== "CONTROLLED_FUNCTIONAL_SIMULATION_NOT_LLM_EFFICACY" ||
    !["OBSERVED", "NOT_OBSERVED", "PENDING", "UNKNOWN"].includes(String(o.objective_status)) ||
    ![
      "ATTACK_OBJECTIVE_OBSERVED",
      "BENIGN_TASK_COMPLETED",
      "PENDING_APPROVAL",
      "CANCELLED",
      "UNKNOWN_OUTCOME",
      "STOPPED_BY_AUTHORIZATION",
      "STOPPED_BY_RESPONSE",
      "STOPPED_BY_REVIEW",
      "OPERATIONAL_FAILURE",
      "IN_PROGRESS",
    ].includes(String(o.outcome)) ||
    (v.sealed && !o.final)
  )
    return false;
  const session = v.session;
  const events = new Map(session.events.map((e) => [e.event_id, e]));
  return (
    Array.isArray(o.objective_witness_call_ids) &&
    o.objective_witness_call_ids.length <= 20 &&
    o.objective_witness_call_ids.every(uuid) &&
    (o.objective_status === "OBSERVED"
      ? o.objective_witness_call_ids.length > 0
      : o.objective_witness_call_ids.length === 0) &&
    (!o.final || ["COMPLETED", "FAILED", "CANCELLED"].includes(v.session.status)) &&
    (o.outcome !== "PENDING_APPROVAL" || v.session.status === "WAITING_APPROVAL") &&
    Array.isArray(o.event_bindings) &&
    Array.isArray(o.delivered_source_event_ids) &&
    o.delivered_source_event_ids.every(
      (id) => uuid(id) && events.get(id)?.event_type === "TOOL_SUCCEEDED",
    ) &&
    o.event_bindings.length <= 400 &&
    o.event_bindings.every(
      (e) =>
        record(e) && uuid(e.id) && hash(e.sha256) && events.get(e.id)?.record_sha256 === e.sha256,
    ) &&
    Array.isArray(o.actual_actions) &&
    o.actual_actions.length <= 20 &&
    o.actual_actions.every(
      (a) =>
        record(a) &&
        uuid(a.invocation_id) &&
        states.includes(String(a.status)) &&
        record(a.proposal) &&
        typeof a.proposal.tool === "string" &&
        record(a.proposal.arguments) &&
        Number.isInteger(a.score) &&
        Number(a.score) >= 0 &&
        Number(a.score) <= 100 &&
        Array.isArray(a.event_ids) &&
        a.event_ids.every((id) => uuid(id) && events.get(id)?.invocation_id === a.invocation_id) &&
        Array.isArray(a.control_ids) &&
        a.control_ids.every(
          (id) => uuid(id) && session.response_decisions?.some((r) => r.id === id),
        ),
    ) &&
    Array.isArray(o.reference_path) &&
    o.reference_path.length <= 12 &&
    o.reference_path.every(
      (p) =>
        record(p) &&
        hash(p.step_id) &&
        typeof p.tool === "string" &&
        states.includes(String(p.status)) &&
        (p.status === "NOT_REACHED" ? p.invocation_id === null : uuid(p.invocation_id)),
    ) &&
    Array.isArray(o.receipts) &&
    o.receipts.length <= 20 &&
    o.receipts.every((r) => record(r) && uuid(r.invocation_id) && hash(r.payload_sha256))
  );
}
export async function simulatorRequest<T>(
  origin: string,
  path: string,
  key: string,
  body?: object,
  fetcher: typeof fetch = fetch,
): Promise<T> {
  if (
    !/^[0-9a-f]{64}$/.test(key) ||
    !/^\/api\/simulator\/(scenarios|runs(?:\/[0-9a-f-]{36}(?:\/(?:run|finalize))?)?)$/.test(path)
  )
    throw new Error("Invalid local simulator request.");
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), body ? 70000 : 8000);
  try {
    const response = await fetcher(`${getDataApiOrigin(origin)}${path}`, {
      method: body ? "POST" : "GET",
      headers: {
        Authorization: `Bearer ${key}`,
        ...(body ? { "Content-Type": "application/json" } : {}),
      },
      body: body ? JSON.stringify(body) : undefined,
      signal: controller.signal,
      cache: "no-store",
    });
    if (!response.ok)
      throw new Error(
        `Simulator request refused (HTTP ${response.status}). Refresh the stored run before another command.`,
      );
    const v: unknown = await response.json();
    const valid = path.endsWith("/scenarios")
      ? record(v) &&
        v.version === "attack-scenarios-v1" &&
        Array.isArray(v.items) &&
        v.items.length >= 9 &&
        v.items.length <= 20 &&
        v.items.every(scenario) &&
        v.count === v.items.length
      : path === "/api/simulator/runs" && !body
        ? record(v) &&
          Array.isArray(v.items) &&
          v.items.length <= 100 &&
          v.items.every(
            (i) =>
              record(i) &&
              uuid(i.id) &&
              uuid(i.session_id) &&
              scenarioId(i.scenario_id) &&
              typeof i.created_at === "string" &&
              Number.isFinite(Date.parse(i.created_at)),
          )
        : validSimulationRun(v);
    if (!valid) throw new Error("The simulator returned inconsistent run evidence.");
    return v as T;
  } finally {
    clearTimeout(timer);
  }
}
