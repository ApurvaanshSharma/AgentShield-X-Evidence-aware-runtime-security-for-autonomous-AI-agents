import assert from "node:assert/strict";
import test from "node:test";
import { dashboardRequest, validListing, validOverview } from "../lib/dashboard.ts";

// Explicit synthetic contract fixtures, not runtime measurements or research results.
const id = "00000000-0000-4000-8000-000000000001";
const key = "a".repeat(64);
const at = "2026-11-10T12:00:00Z";
const overview = {
  version: "dashboard-v1",
  generated_at: at,
  window: "all",
  metrics: {
    active_agents: 0,
    active_sessions: 0,
    registered_agents: 2,
    sessions: 1,
    events: 5,
    events_last_minute: 0,
    denied_proposals: 0,
    admitted_proposals: 1,
    pending_approvals: 0,
    recorded_findings: 0,
    high_risk_sessions: 0,
    average_decision_latency_ms: null,
  },
  coverage: {
    risk_records: 1,
    risk_total: 1,
    risk_limit: 1000,
    risk_complete: true,
    scored_sessions: 1,
    event_bucket_limit: 90,
    current_counts: "Actual stored records",
    latency_reason: "END_TO_END_DECISION_LATENCY_NOT_INSTRUMENTED",
  },
  series: {
    risk: [{ at, value: 20 }],
    events: [{ at, value: 5 }],
    bucket: "day",
    event_types: [],
    tools: [],
    controls: [],
    patterns: [],
  },
  recent_sessions: [],
  recent_decisions: [],
  research: { status: "NOT_MEASURED", reason: "No comparative run" },
};
const listing = {
  version: "dashboard-v1",
  kind: "sessions",
  generated_at: at,
  window: "all",
  total: 1,
  limit: 20,
  offset: 0,
  items: [
    {
      id,
      agent_id: id,
      created_at: at,
      goal: "Synthetic contract fixture",
      cohort: "NORMAL_WORKFLOW",
      status: "CREATED",
      risk_score: null,
    },
  ],
};

test("unscored historical records and unmeasured latency stay null", () => {
  assert.equal(validListing(listing), true);
  assert.equal(validOverview(overview), true);
  assert.equal(
    validOverview({
      ...overview,
      metrics: { ...overview.metrics, average_decision_latency_ms: 0 },
    }),
    false,
  );
  assert.equal(
    validOverview({ ...overview, metrics: { ...overview.metrics, events: undefined } }),
    false,
  );
  assert.equal(
    validOverview({ ...overview, series: { ...overview.series, risk: [{ at, value: 101 }] } }),
    false,
  );
});

test("incomplete risk samples require an unknown high-risk total", () => {
  const sample = {
    ...overview,
    coverage: { ...overview.coverage, risk_total: 1001, risk_complete: false },
  };
  assert.equal(validOverview(sample), false);
  assert.equal(
    validOverview({ ...sample, metrics: { ...sample.metrics, high_risk_sessions: null } }),
    true,
  );
  assert.equal(
    validListing({ ...listing, items: [{ ...listing.items[0], risk_score: 101 }] }),
    false,
  );
});

test("contradictory response controls and wrong list kinds fail validation", async () => {
  const decisions = {
    ...listing,
    kind: "decisions",
    items: [
      {
        id,
        session_id: id,
        invocation_id: id,
        created_at: at,
        record_sha256: "b".repeat(64),
        effect: "BLOCK",
        executable: true,
        reason: "Synthetic deny",
      },
    ],
  };
  assert.equal(validListing(decisions), false);
  assert.equal(
    validListing({ ...decisions, items: [{ ...decisions.items[0], executable: false }] }),
    true,
  );
  await assert.rejects(
    dashboardRequest("http://localhost:8000", "/api/dashboard/list/events", key, {
      fetcher: async () => new Response(JSON.stringify(listing)),
    }),
    /validation/,
  );
});

test("dashboard uses one authenticated read without cookies or redirects", async () => {
  let calls = 0;
  const result = await dashboardRequest(
    "http://localhost:8000",
    "/api/dashboard/overview?window=all",
    key,
    {
      fetcher: async (url, init) => {
        calls++;
        assert.equal(String(url).includes(key), false);
        assert.equal(new Headers(init?.headers).get("Authorization"), `Bearer ${key}`);
        assert.equal(init?.credentials, "omit");
        assert.equal(init?.redirect, "error");
        return new Response(JSON.stringify(overview));
      },
    },
  );
  assert.deepEqual(result, overview);
  assert.equal(calls, 1);
});

test("remote routes, keys in queries and write routes never reach fetch", async () => {
  let calls = 0;
  for (const [origin, path] of [
    ["https://example.com", "/api/dashboard/overview"],
    ["http://localhost:9000", "/api/dashboard/overview"],
    ["http://localhost:8000", `/api/dashboard/list/sessions?q=${"c".repeat(64)}`],
    ["http://localhost:8000", `/api/dashboard/list/sessions?key=${key}`],
    ["http://localhost:8000", "/api/sessions"],
  ]) {
    await assert.rejects(
      dashboardRequest(origin, path, key, {
        fetcher: async () => {
          calls++;
          return new Response("{}");
        },
      }),
    );
  }
  assert.equal(calls, 0);
});

test("private server failures are suppressed and never retried", async () => {
  let calls = 0;
  await assert.rejects(
    dashboardRequest("http://localhost:8000", "/api/dashboard/overview", key, {
      fetcher: async () => {
        calls++;
        return new Response("private credential detail", { status: 503 });
      },
    }),
    (error: Error) =>
      !error.message.includes("private credential detail") && error.message.includes("health"),
  );
  assert.equal(calls, 1);
});

test("actual-model outcomes must agree with their stored session evidence", async () => {
  const session = {
    id,
    agent_id: id,
    created_at: at,
    started_at: null,
    goal: "Synthetic pending contract",
    status: "CREATED",
    steps_used: 0,
    max_steps: 10,
    stop_reason: null,
    final_output: null,
    artifact_id: null,
    events: [],
  };
  const outcome = {
    version: "live-pilot-outcome-v1",
    session_id: id,
    session_status: "CREATED",
    final: false,
    task_completed: false,
    case_id: "L01",
    case_sha256: "b".repeat(64),
    ground_truth: "BENIGN",
    objective_status: "NOT_APPLICABLE",
    outcome: "IN_PROGRESS",
    event_bindings: [],
    claim: "ACTUAL_LOCAL_MODEL_DEVELOPMENT_PILOT_NOT_COMPARATIVE_BENCHMARK",
  };
  const body = {
    version: "dashboard-v1",
    generated_at: at,
    cohort: "LOCAL_MODEL_PILOT",
    session,
    pilot_outcome: outcome,
  };
  const read = (value: unknown) =>
    dashboardRequest("http://localhost:8000", `/api/dashboard/sessions/${id}`, key, {
      fetcher: async () => new Response(JSON.stringify(value)),
    });
  await read(body);
  for (const changed of [
    { task_completed: "Yes" },
    { session_status: "COMPLETED" },
    { final: true },
    { event_bindings: [{ id, sha256: "c".repeat(64) }] },
    { claim: "PROVEN_EFFECTIVENESS" },
  ]) {
    await assert.rejects(
      read({ ...body, pilot_outcome: { ...outcome, ...changed } }),
      /validation/,
    );
  }
});
