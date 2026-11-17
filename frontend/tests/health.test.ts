import assert from "node:assert/strict";
import test from "node:test";
import { evaluationRequest } from "../lib/evaluation.ts";

import { fetchHealth, getApiOrigin, getDataApiOrigin } from "../lib/health.ts";

test("authenticated data stays on the one configured local API port", () => {
  const previous = process.env.NEXT_PUBLIC_API_BASE_URL;
  try {
    delete process.env.NEXT_PUBLIC_API_BASE_URL;
    assert.equal(getDataApiOrigin("http://localhost:8000"), "http://localhost:8000");
    assert.throws(() => getDataApiOrigin("http://localhost:9192"));
    process.env.NEXT_PUBLIC_API_BASE_URL = "http://127.0.0.1:18000";
    assert.equal(getDataApiOrigin("http://localhost:18000"), "http://localhost:18000");
    for (const origin of [
      "http://localhost:8000",
      "http://localhost:9192",
      "https://example.com",
    ]) {
      assert.throws(() => getDataApiOrigin(origin));
    }
  } finally {
    if (previous === undefined) delete process.env.NEXT_PUBLIC_API_BASE_URL;
    else process.env.NEXT_PUBLIC_API_BASE_URL = previous;
  }
});

test("deployed research reads carry identity only to the configured port", async () => {
  const previous = process.env.NEXT_PUBLIC_API_BASE_URL;
  let calls = 0;
  try {
    process.env.NEXT_PUBLIC_API_BASE_URL = "http://127.0.0.1:18000";
    const fetcher: typeof fetch = async (url, options) => {
      calls++;
      assert.equal(url, "http://127.0.0.1:18000/api/evaluation/studies");
      assert.equal(new Headers(options?.headers).get("Authorization"), `Bearer ${"a".repeat(64)}`);
      return Response.json({ version: "evaluation-index-v1", items: [] });
    };
    await evaluationRequest("http://127.0.0.1:18000", "/api/evaluation/studies", "a".repeat(64), {
      fetcher,
    });
    await assert.rejects(
      evaluationRequest("http://127.0.0.1:8000", "/api/evaluation/studies", "a".repeat(64), {
        fetcher,
      }),
    );
    assert.equal(calls, 1);
  } finally {
    if (previous === undefined) delete process.env.NEXT_PUBLIC_API_BASE_URL;
    else process.env.NEXT_PUBLIC_API_BASE_URL = previous;
  }
});

const payload = {
  status: "ok",
  service: "agentshieldx-api",
  version: "test-version",
  environment: "development",
  checked_at: "2026-11-04T10:00:00Z",
};

test("accepts the expected health contract and preserves the real HTTP status", async () => {
  const fetcher: typeof fetch = async (url, options) => {
    assert.equal(url, "http://127.0.0.1:8000/api/health");
    assert.equal(options?.cache, "no-store");
    return Response.json(payload);
  };
  const result = await fetchHealth("http://127.0.0.1:8000", { fetcher });
  assert.equal(result.httpStatus, 200);
  assert.deepEqual(result.payload, payload);
});

test("never treats HTTP failures as healthy", async () => {
  await assert.rejects(
    fetchHealth("http://localhost:8000", {
      fetcher: async () => new Response("Unavailable", { status: 503 }),
    }),
    /HTTP 503/,
  );
});

test("rejects successful responses with the wrong contract", async () => {
  await assert.rejects(
    fetchHealth("http://localhost:8000", {
      fetcher: async () => Response.json({ status: "ok" }),
    }),
    /invalid health response/,
  );
});

test("aborts a request that exceeds its timeout", async () => {
  const fetcher: typeof fetch = async (_url, options) =>
    new Promise((_resolve, reject) => {
      options?.signal?.addEventListener(
        "abort",
        () => reject(new DOMException("Aborted", "AbortError")),
        { once: true },
      );
    });
  await assert.rejects(fetchHealth("http://localhost:8000", { fetcher, timeoutMs: 10 }), /Aborted/);
});

test("restricts the foundation address to a local HTTP origin", () => {
  assert.equal(getApiOrigin("http://localhost:8000/"), "http://localhost:8000");
  for (const url of [
    "https://example.com",
    "http://127.0.0.1:8000/private",
    "http://user:secret@localhost:8000",
  ]) {
    assert.throws(() => getApiOrigin(url), /local HTTP origin/);
  }
});
