import assert from "node:assert/strict";
import test from "node:test";
import { agentRequest } from "../lib/agent.ts";
import { artifactRequest } from "../lib/artifact.ts";
import { evidenceRequest } from "../lib/provenance.ts";

// Disposable transport fixtures; no real key or research observation.
const key = "a".repeat(64);
const id = "00000000-0000-4000-8000-000000000001";
const path = `/api/sessions/${id}/report`;
const base = "http://127.0.0.1:8000";

test("session reads refuse absent or malformed identity before contacting the API", async () => {
  let calls = 0;
  for (const accessKey of ["", "invalid", "a".repeat(63)]) {
    await assert.rejects(
      agentRequest(base, `/api/sessions/${id}`, {
        accessKey,
        fetcher: async () => {
          calls++;
          throw new Error("must not fetch");
        },
      }),
      /Sign in/,
    );
  }
  assert.equal(calls, 0);
});

test("stored artifacts require a literal local origin, fixed path and header identity", async () => {
  let calls = 0;
  const fetcher: typeof fetch = async () => {
    calls++;
    throw new Error("must not fetch");
  };
  for (const [origin, target, credential] of [
    ["https://evil.example", path, key],
    [base, `${path}?key=${key}`, key],
    [base, `/api/sessions/${id}/run`, key],
    [base, "//evil.example/report", key],
    [base, path, ""],
  ]) {
    await assert.rejects(artifactRequest(origin, target, credential, { fetcher }));
  }
  assert.equal(calls, 0);
});

test("downloads preserve actual text and never send cookies or follow redirects", async () => {
  const blob = await artifactRequest(base, path, key, {
    fetcher: async (url, options) => {
      assert.equal(url, `${base}${path}`);
      assert.deepEqual(options?.headers, { Authorization: `Bearer ${key}` });
      assert.equal(options?.cache, "no-store");
      assert.equal(options?.credentials, "omit");
      assert.equal(options?.redirect, "error");
      return new Response("<script>fictional source text</script>", {
        headers: { "Content-Type": "text/plain; charset=utf-8" },
      });
    },
  });
  assert.equal(blob.type, "text/plain");
  assert.equal(await blob.text(), "<script>fictional source text</script>");
});

test("HTML, upstream errors and oversized declared or streamed artifacts are refused", async () => {
  let cancelled = false;
  const responses = [
    new Response("private upstream body", { status: 403 }),
    new Response("<html>unsafe</html>", { headers: { "Content-Type": "text/html" } }),
    new Response("too big", {
      headers: { "Content-Type": "text/plain", "Content-Length": "4000001" },
    }),
    new Response(
      new ReadableStream({
        start(controller) {
          controller.enqueue(new Uint8Array(4_000_001));
        },
        cancel() {
          cancelled = true;
        },
      }),
      { headers: { "Content-Type": "text/plain" } },
    ),
  ];
  for (const response of responses) {
    let calls = 0;
    await assert.rejects(
      artifactRequest(base, path, key, {
        fetcher: async () => {
          calls++;
          return response;
        },
      }),
      (error: Error) => {
        assert.doesNotMatch(error.message, /private|unsafe/);
        return true;
      },
    );
    assert.equal(calls, 1);
  }
  assert.equal(cancelled, true);
});

test("download timeout and caller cancellation abort a single request", async () => {
  const fetcher: typeof fetch = async (_url, options) =>
    new Promise((_resolve, reject) => {
      const abort = () => reject(new Error("synthetic aborted"));
      if (options?.signal?.aborted) abort();
      else options?.signal?.addEventListener("abort", abort, { once: true });
    });
  await assert.rejects(artifactRequest(base, path, key, { fetcher, timeoutMs: 5 }));
  const controller = new AbortController();
  controller.abort();
  await assert.rejects(artifactRequest(base, path, key, { fetcher, signal: controller.signal }));
});

test("legacy agent and evidence reads use identity without redirect or cookies", async () => {
  const fetcher: typeof fetch = async (_url, options) => {
    assert.equal(options?.credentials, "omit");
    assert.equal(options?.redirect, "error");
    assert.deepEqual(options?.headers, { Authorization: `Bearer ${key}` });
    return new Response(JSON.stringify({ items: [] }));
  };
  await evidenceRequest(base, "/api/incidents", undefined, fetcher, key);
  await assert.rejects(
    agentRequest(base, "/api/sessions/stored", { fetcher, accessKey: key }),
    /invalid agent response/,
  );
});
