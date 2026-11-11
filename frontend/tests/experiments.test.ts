import assert from "node:assert/strict";
import test from "node:test";
import { experimentRequest, validRate, validReport } from "../lib/experiments.ts";

// Explicit synthetic contract fixtures; none of these values are research results.
const id = "00000000-0000-4000-8000-000000000001",
  key = "a".repeat(64);
const empty = {
  version: "experiment-report-v1",
  campaign_id: id,
  cohort: "SCRIPTED",
  created_at: "2026-11-11T00:00:00Z",
  planned: 4,
  attempted: 0,
  completed_records: 0,
  unfinished: [],
  trials: [],
  manifest_sha256: "b".repeat(64),
  source_sha256: "c".repeat(64),
  scope: "DEVELOPMENT_CORRECTNESS_NOT_HELD_OUT_EVALUATION",
  limits: "Synthetic contract fixture",
  metrics: {
    configurations: {},
    hypothesis_verdicts: null,
    paired_allowed_invocation_overhead: {},
  },
};

test("empty denominators are unavailable and impossible arithmetic fails", () => {
  assert.equal(validRate({ numerator: 0, denominator: 0, value: null }), true);
  assert.equal(validRate({ numerator: 0, denominator: 0, value: 0 }), false);
  assert.equal(validRate({ numerator: 2, denominator: 1, value: 2 }), false);
  assert.equal(validRate({ numerator: 1, denominator: 2, value: 0.7 }), false);
  assert.equal(validRate({ numerator: 1, denominator: 2, value: 0.5 }), true);
});
test("a planned campaign never invents attempts, completions or a hypothesis verdict", () => {
  assert.equal(validReport(empty), true);
  for (const change of [
    { attempted: 5 },
    { completed_records: 1 },
    { planned: 109 },
    { planned: 3 },
    { metrics: { ...empty.metrics, hypothesis_verdicts: "SUPPORTED" } },
    { unfinished: [id] },
  ])
    assert.equal(validReport({ ...empty, ...change }), false);
});
test("local evidence reads authenticate once without cookies or retries", async () => {
  let calls = 0;
  const value = await experimentRequest(
    "http://localhost:8000",
    `/api/experiments/campaigns/${id}`,
    key,
    {
      fetcher: async (url, options) => {
        calls++;
        assert.equal(String(url).includes(key), false);
        assert.equal(new Headers(options?.headers).get("Authorization"), `Bearer ${key}`);
        assert.equal(options?.credentials, "omit");
        assert.equal(options?.redirect, "error");
        return new Response(JSON.stringify(empty));
      },
    },
  );
  assert.deepEqual(value, empty);
  assert.equal(calls, 1);
});
test("unexpected origins, mode controls and key URLs never reach fetch", async () => {
  let calls = 0;
  for (const [origin, path] of [
    ["https://example.com", "/api/experiments/campaigns"],
    ["http://localhost:9000", "/api/experiments/campaigns"],
    ["http://localhost:8000", `/api/experiments/campaigns?key=${key}`],
    ["http://localhost:8000", `/api/experiments/campaigns/${id}/run`],
  ])
    await assert.rejects(
      experimentRequest(origin, path, key, {
        fetcher: async () => {
          calls++;
          return new Response("{}");
        },
      }),
    );
  assert.equal(calls, 0);
});
test("traces cannot silently cross campaign, trial or chain boundaries", async () => {
  const trace = {
    version: "experiment-trace-v1",
    campaign_id: id,
    trial_id: id,
    records: [
      {
        sequence: 1,
        kind: "TRIAL_START",
        sha256: "b".repeat(64),
        previous_sha256: null,
        payload: {},
      },
    ],
  };
  const read = (v: unknown) =>
    experimentRequest(
      "http://localhost:8000",
      `/api/experiments/campaigns/${id}/trials/${id}`,
      key,
      { fetcher: async () => new Response(JSON.stringify(v)) },
    );
  await read(trace);
  for (const changed of [
    { ...trace, trial_id: "wrong" },
    { ...trace, campaign_id: "wrong" },
    { ...trace, records: [{ ...trace.records[0], previous_sha256: "c".repeat(64) }] },
  ])
    await assert.rejects(read(changed), /validation/);
});
test("upstream failure bodies stay private and are not retried", async () => {
  let calls = 0;
  await assert.rejects(
    experimentRequest("http://localhost:8000", "/api/experiments/campaigns", key, {
      fetcher: async () => {
        calls++;
        return new Response("private failure data", { status: 503 });
      },
    }),
    (error: Error) => !error.message.includes("private failure data"),
  );
  assert.equal(calls, 1);
});
