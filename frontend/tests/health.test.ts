import assert from "node:assert/strict";
import test from "node:test";

import { fetchHealth, getApiOrigin } from "../lib/health.ts";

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
