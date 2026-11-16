import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
import { evaluationRequest, validStudy } from "../lib/evaluation.ts";

const key = "a".repeat(64),
  id = "12345678-1234-1234-1234-123456789abc";
test("research reads never send identity to remote, query or execution routes", async () => {
  let calls = 0;
  for (const [origin, path] of [
    ["https://example.com", "/api/evaluation/studies"],
    ["http://localhost:8000", "/api/evaluation/studies?key=private"],
    ["http://localhost:8000", `/api/evaluation/studies/${id}/run`],
    ["http://localhost:9192", "/api/evaluation/studies"],
  ])
    await assert.rejects(
      evaluationRequest(origin, path, key, {
        fetcher: async () => {
          calls++;
          return new Response("{}");
        },
      }),
    );
  assert.equal(calls, 0);
});
test("study index is header-authenticated once, with no cookies or redirects", async () => {
  const index = { version: "evaluation-index-v1", items: [] };
  let calls = 0;
  const actual = await evaluationRequest("http://localhost:8000", "/api/evaluation/studies", key, {
    fetcher: async (_url, options) => {
      calls++;
      assert.equal(new Headers(options?.headers).get("Authorization"), `Bearer ${key}`);
      assert.equal(options?.credentials, "omit");
      assert.equal(options?.redirect, "error");
      return new Response(JSON.stringify(index));
    },
  });
  assert.deepEqual(actual, index);
  assert.equal(calls, 1);
});
test("failed research verification hides upstream content and never retries", async () => {
  let calls = 0;
  await assert.rejects(
    evaluationRequest("http://localhost:8000", `/api/evaluation/studies/${id}`, key, {
      fetcher: async () => {
        calls++;
        return new Response("private study failure detail", { status: 503 });
      },
    }),
    (error: Error) => !error.message.includes("private study failure detail"),
  );
  assert.equal(calls, 1);
});

test("published actual study validates without hiding cohort, revision or H3 mismatches", () => {
  const study = JSON.parse(
    readFileSync(
      new URL("../../docs/figures/phase-17/study-results.json", import.meta.url),
      "utf8",
    ),
  );
  assert.equal(validStudy(study), true);
  for (const mutate of [
    (v: typeof study) => {
      v.cohorts.LOCAL_MODEL.trials[0].cohort = "SCRIPTED";
    },
    (v: typeof study) => {
      v.analysis_revision.reexecuted_trials = 1;
    },
    (v: typeof study) => {
      v.analysis_revision.execution_source_sha256 = "b".repeat(64);
    },
    (v: typeof study) => {
      v.human_study.status = "SUPPORTED";
    },
  ]) {
    const changed = structuredClone(study);
    mutate(changed);
    assert.equal(validStudy(changed), false);
  }
});
