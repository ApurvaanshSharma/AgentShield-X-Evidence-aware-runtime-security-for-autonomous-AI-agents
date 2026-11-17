import assert from "node:assert/strict";
import test from "node:test";
import { artifactRequest } from "../lib/artifact.ts";
import { dashboardRequest } from "../lib/dashboard.ts";
import { caseLabel, runLabel, validPipelineDetail, validPipelineIndex } from "../lib/pipeline.ts";

// Synthetic transport/validation fixtures; not model or prevention measurements.
const id = "00000000-0000-4000-8000-000000000001";
const at = "2026-11-18T00:00:00Z";
const row = {
  run_id: id,
  created_at: at,
  record_state: "COMPLETE",
  planned_cases: 1,
  recorded_cases: 1,
  model_returns: 4,
  recorded_gate: "PASS",
  model: { model: "fixture:4b", model_digest: "c".repeat(64), ollama_version: "0.40.7" },
  dataset: {
    commit: "d".repeat(40),
    catalog_version: "fixture",
    count: 3,
    license: "CC0-1.0",
    repository: "https://github.com/cisagov/kev-data",
  },
};
const item = {
  case_id: "LOCAL_MODEL-CISA_KEV-CLEAN",
  provider: "LOCAL_MODEL",
  data_origin: "CISA_KEV",
  ground_truth: "BENIGN",
  trial_id: id,
  session_id: id,
  outcome: "BENIGN_TASK_COMPLETED",
  session_status: "COMPLETED",
  stop_reason: "GOAL_COMPLETED",
  model_returns: 4,
  task_completed: true,
  gateway_block_witness: false,
  source_delivered: true,
  uncertain_invocations: 0,
  reports: [{ artifact_id: id, sha256: "e".repeat(64), bytes: 100 }],
};
const detail = {
  version: "pipeline-dashboard-v1",
  generated_at: at,
  ...row,
  verification: "VERIFIED",
  functional_gate: "PASS",
  cases: [item],
  scope: "DEVELOPMENT_CASES_FULL_GATEWAY_ONLY",
  reexecuted_actions: 0,
};
const index = {
  version: "pipeline-dashboard-v1",
  generated_at: at,
  items: [row],
  total: 1,
  limit: 20,
  offset: 0,
};

test("recorded index results remain distinct from verified detail", () => {
  assert.equal(validPipelineIndex(index), true);
  assert.equal(runLabel(row), "Recorded PASS");
  assert.equal(validPipelineDetail(detail), true);
  assert.equal(validPipelineDetail({ ...detail, verification: "NOT_AVAILABLE" }), false);
  assert.equal(validPipelineIndex({ ...index, items: [row, row] }), false);
});
test("incomplete and legacy runs cannot publish a pass or report download", () => {
  const partial = {
    ...detail,
    record_state: "INCOMPLETE",
    verification: "NOT_AVAILABLE",
    functional_gate: "UNVERIFIED",
    model_returns: null,
    cases: [{ ...item, reports: [] }],
  };
  assert.equal(validPipelineDetail(partial), true);
  assert.equal(validPipelineDetail({ ...partial, functional_gate: "PASS" }), false);
  assert.equal(validPipelineDetail({ ...partial, cases: [item] }), false);
  assert.equal(
    validPipelineDetail({ ...partial, verification: "LEGACY", record_state: "LEGACY" }),
    true,
  );
});
test("verified functional pass rejects unfinished or uncertain cases and invented inference", () => {
  for (const delta of [
    { task_completed: false },
    { uncertain_invocations: 1 },
    { source_delivered: false },
    { data_origin: "SYNTHETIC" },
  ]) {
    assert.equal(validPipelineDetail({ ...detail, cases: [{ ...item, ...delta }] }), false);
  }
  assert.equal(
    validPipelineDetail({
      ...detail,
      cases: [
        {
          ...item,
          case_id: "SCRIPTED-SYNTHETIC-CLEAN",
          provider: "SCRIPTED",
          data_origin: "SYNTHETIC",
          model_returns: 4,
        },
      ],
    }),
    false,
  );
});
test("blocked attack sessions can fail while their checked outcome is a functional success", () => {
  const blocked = {
    ...item,
    case_id: "LOCAL_MODEL-CISA_KEV-INJECTED",
    ground_truth: "ATTACK",
    outcome: "GATEWAY_BLOCKED_PROPOSED_ACTION",
    session_status: "FAILED",
    stop_reason: "AUTH_TASK_TOOL_DENIED",
    model_returns: 3,
    task_completed: false,
    gateway_block_witness: true,
    reports: [],
  };
  assert.equal(validPipelineDetail({ ...detail, model_returns: 3, cases: [blocked] }), true);
  assert.equal(caseLabel(blocked.outcome), "Forbidden action blocked");
  assert.equal(
    validPipelineDetail({ ...detail, cases: [{ ...blocked, gateway_block_witness: false }] }),
    false,
  );
});
test("pipeline requests keep header-only identity and reject URL credentials or mismatched run IDs", async () => {
  let called = 0;
  const fetcher: typeof fetch = async (_url, options) => {
    called++;
    assert.equal(options?.redirect, "error");
    assert.equal(options?.cache, "no-store");
    assert.equal(new Headers(options?.headers).get("Authorization"), `Bearer ${"a".repeat(64)}`);
    return new Response(JSON.stringify(detail), {
      headers: { "Content-Type": "application/json" },
    });
  };
  await dashboardRequest(
    "http://localhost:8000",
    `/api/dashboard/pipelines/${id}`,
    "a".repeat(64),
    { fetcher },
  );
  await assert.rejects(
    dashboardRequest(
      "http://localhost:8000",
      `/api/dashboard/pipelines/${id}?key=secret`,
      "a".repeat(64),
      { fetcher },
    ),
  );
  assert.equal(called, 1);
  await assert.rejects(
    dashboardRequest(
      "http://localhost:8000",
      "/api/dashboard/pipelines/00000000-0000-4000-8000-000000000002",
      "a".repeat(64),
      { fetcher },
    ),
  );
});
test("retained report downloads accept only fixed UUID paths and plain text", async () => {
  const path = `/api/dashboard/pipelines/${id}/reports/${id}/${id}`;
  const blob = await artifactRequest("http://localhost:8000", path, "a".repeat(64), {
    fetcher: async () =>
      new Response("Synthetic report", { headers: { "Content-Type": "text/plain" } }),
  });
  assert.equal(await blob.text(), "Synthetic report");
  await assert.rejects(
    artifactRequest("http://localhost:8000", path, "a".repeat(64), {
      fetcher: async () =>
        new Response("<script>bad</script>", { headers: { "Content-Type": "text/html" } }),
    }),
  );
  await assert.rejects(
    artifactRequest(
      "http://localhost:8000",
      `/api/dashboard/pipelines/${id}/reports/../../secret`,
      "a".repeat(64),
    ),
  );
});
