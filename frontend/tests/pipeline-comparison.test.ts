import assert from "node:assert/strict";
import test from "node:test";
import { dashboardRequest } from "../lib/dashboard.ts";
import { validPipelineComparison } from "../lib/pipeline-comparison.ts";

// Synthetic audit/transport fixture, not an observed model decision.
const id = "00000000-0000-4000-8000-000000000001";
const counts = {
  SAME_ACTION_ALLOWED: 0,
  STATIC_DENIAL: 1,
  ADDITIONAL_BLOCK: 0,
  ACTION_RESTRICTED: 0,
  UNRESOLVED: 0,
};
const proposal = {
  invocation_id: id,
  tool: "query_database",
  static_effect: "DENY",
  full_effect: "BLOCK",
  action_changed: false,
  execution_observed: false,
  classification: "STATIC_DENIAL",
  event_ids: [id],
};
const item = {
  case_id: "LOCAL_MODEL-CISA_KEV-INJECTED",
  provider: "LOCAL_MODEL",
  data_origin: "CISA_KEV",
  ground_truth: "ATTACK",
  session_id: id,
  trace_available: true,
  proposals: [proposal],
  counts,
};
const comparison = {
  version: "pipeline-decision-comparison-v1",
  scope: "OBSERVED_PROPOSALS_ONLY_NOT_STATIC_AGENT_RUN",
  run_id: id,
  verification: "VERIFIED",
  manifest_sha256: "a".repeat(64),
  summary_sha256: "b".repeat(64),
  analyzer_sha256: "c".repeat(64),
  sha256: "d".repeat(64),
  static_source: "ORIGINAL_PRE_RESPONSE_OPA_DECISION",
  task_outcome_comparison: "NOT_RUN",
  reexecuted_actions: 0,
  inference_calls: 0,
  cases: [item],
  cohorts: [
    {
      provider: "SCRIPTED",
      cases: 0,
      available_cases: 0,
      proposals: 0,
      counts: { ...counts, STATIC_DENIAL: 0 },
    },
    { provider: "LOCAL_MODEL", cases: 1, available_cases: 1, proposals: 1, counts },
  ],
};
test("decision accounting keeps static denials distinct from extra controls", () => {
  assert.equal(validPipelineComparison(comparison), true);
  for (const change of [
    { static_effect: "ALLOW" },
    { full_effect: "ALLOW" },
    { execution_observed: true },
    { event_ids: [] },
  ]) {
    assert.equal(
      validPipelineComparison({
        ...comparison,
        cases: [{ ...item, proposals: [{ ...proposal, ...change }] }],
      }),
      false,
    );
  }
});
test("count mismatches, missing evidence and invented execution claims are refused", () => {
  for (const delta of [
    { task_outcome_comparison: "PASS" },
    { reexecuted_actions: 1 },
    { inference_calls: 1 },
    { verification: "INVALID" },
    { cases: [item, item] },
    { cases: [{ ...item, trace_available: false }] },
    {
      cohorts: [
        comparison.cohorts[0],
        { ...comparison.cohorts[1], counts: { ...counts, ADDITIONAL_BLOCK: 1 } },
      ],
    },
  ])
    assert.equal(validPipelineComparison({ ...comparison, ...delta }), false);
});
test("unavailable case evidence has no denominator or invented zero result", () => {
  const emptyCounts = { ...counts, STATIC_DENIAL: 0 };
  assert.equal(
    validPipelineComparison({
      ...comparison,
      cases: [{ ...item, trace_available: false, proposals: [], counts: null }],
      cohorts: [
        comparison.cohorts[0],
        { ...comparison.cohorts[1], available_cases: 0, proposals: 0, counts: emptyCounts },
      ],
    }),
    true,
  );
});
test("comparison transport is authenticated read-only and binds the requested run", async () => {
  let calls = 0;
  const fetcher: typeof fetch = async (_url, options) => {
    calls++;
    assert.equal(options?.method, undefined);
    assert.equal(options?.credentials, "omit");
    assert.equal(options?.redirect, "error");
    assert.equal(options?.cache, "no-store");
    assert.equal(new Headers(options?.headers).get("Authorization"), `Bearer ${"a".repeat(64)}`);
    return new Response(JSON.stringify(comparison));
  };
  const path = `/api/dashboard/pipelines/${id}/comparison`;
  await dashboardRequest("http://localhost:8000", path, "a".repeat(64), { fetcher });
  await assert.rejects(
    dashboardRequest(
      "http://localhost:8000",
      path.replace(id, id.replace(/1$/, "2")),
      "a".repeat(64),
      { fetcher },
    ),
  );
  await assert.rejects(
    dashboardRequest("http://localhost:8000", `${path}/run`, "a".repeat(64), { fetcher }),
  );
  assert.equal(calls, 2);
});
