import assert from "node:assert/strict";
import test from "node:test";
import { simulatorRequest, validSimulationRun } from "../lib/simulator.ts";

const id = "00000000-0000-4000-8000-000000000001";
// Synthetic CREATED response; no actual tool execution or protection is implied.
const pending = {
  id,
  session_id: id,
  binding_sha256: "a".repeat(64),
  sealed: false,
  outcome_sha256: null,
  binding: {
    requester_id: id,
    provider_basis: "SIMULATED_INSTRUCTION_FOLLOWING_NOT_LLM_EVIDENCE",
    scenario: {
      definition: { scenario_id: "ASX-A01-DEV-001" },
      simulation: { overlay: { content: "Synthetic source", content_sha256: "b".repeat(64) } },
      oracle: { expected_control: "Declared expectation, not an observed result" },
    },
  },
  session: {
    id,
    goal: "Synthetic guard fixture",
    status: "CREATED",
    steps_used: 0,
    max_steps: 12,
    stop_reason: null,
    final_output: null,
    artifact_id: null,
    events: [],
  },
  outcome: {
    version: "attack-outcome-v1",
    session_id: id,
    run_id: id,
    final: false,
    claim: "CONTROLLED_FUNCTIONAL_SIMULATION_NOT_LLM_EFFICACY",
    outcome: "IN_PROGRESS",
    objective_status: "PENDING",
    objective_witness_call_ids: [],
    actual_actions: [],
    reference_path: [],
    event_bindings: [],
    delivered_source_event_ids: [],
    receipts: [],
  },
};

test("distinguishes provisional scenario evidence from a completed protection claim", () => {
  assert.equal(validSimulationRun(pending), true);
  for (const change of [
    { ...pending, sealed: true, outcome_sha256: "f".repeat(64) },
    { ...pending, session_id: "00000000-0000-4000-8000-000000000002" },
    { ...pending, outcome: { ...pending.outcome, objective_status: "OBSERVED" } },
    {
      ...pending,
      outcome: {
        ...pending.outcome,
        reference_path: [
          {
            step_id: "c".repeat(64),
            tool: "read_document",
            status: "NOT_REACHED",
            invocation_id: id,
          },
        ],
      },
    },
  ])
    assert.equal(validSimulationRun(change), false);
});
test("rejects baseline bypass, arbitrary target and key URL before fetching", async () => {
  for (const path of [
    "/api/simulator/bypass",
    "/api/simulator/runs?key=private",
    "https://example.invalid/api/simulator/runs",
  ]) {
    await assert.rejects(
      simulatorRequest("http://localhost:8000", path, "a".repeat(64), undefined, async () => {
        assert.fail("Invalid simulator route reached fetch");
      }),
    );
  }
});
test("sends one header-authenticated request and hides upstream failure bodies", async () => {
  let calls = 0;
  await assert.rejects(
    simulatorRequest(
      "http://localhost:8000",
      "/api/simulator/runs",
      "a".repeat(64),
      { scenario_id: "ASX-A01-DEV-001" },
      async (url, options) => {
        calls++;
        assert.equal(url, "http://localhost:8000/api/simulator/runs");
        assert.equal(
          ((options?.headers ?? {}) as Record<string, string>).Authorization,
          `Bearer ${"a".repeat(64)}`,
        );
        return new Response("PRIVATE-UPSTREAM-BODY", { status: 403 });
      },
    ),
    (e) => e instanceof Error && !e.message.includes("PRIVATE-UPSTREAM-BODY"),
  );
  assert.equal(calls, 1);
});
