import assert from "node:assert/strict";
import test from "node:test";
import {
  normalizeAccessKey,
  responseRequest,
  validCapabilities,
  validReference,
} from "../lib/response.ts";

const id = "00000000-0000-4000-8000-000000000001";
test("sign-in accepts surrounding paste whitespace and sends only the exact key", async () => {
  const key = "a".repeat(64);
  let calls = 0;
  const user = await responseRequest<{ role: string }>(
    "http://localhost:8000",
    "/api/auth/me",
    normalizeAccessKey(` \t${key}\r\n`),
    undefined,
    async (_url, options) => {
      calls++;
      assert.equal(
        ((options?.headers ?? {}) as Record<string, string>).Authorization,
        `Bearer ${key}`,
      );
      return new Response(
        JSON.stringify({
          id,
          username: "viewer",
          role: "VIEWER",
          can_run: false,
          can_review: false,
          can_reset: false,
        }),
      );
    },
  );
  assert.equal(calls, 1);
  assert.equal(user.role, "VIEWER");
});

test("sign-in refuses malformed input locally without echoing it or sending a request", async () => {
  let calls = 0;
  async function signIn(input: string) {
    return responseRequest(
      "http://localhost:8000",
      "/api/auth/me",
      normalizeAccessKey(input),
      undefined,
      async () => {
        calls++;
        throw new Error("Malformed input reached the network");
      },
    );
  }
  for (const input of [
    "",
    " \r\n",
    "a".repeat(63),
    "a".repeat(65),
    "A".repeat(64),
    `Bearer ${"a".repeat(64)}`,
    `${"a".repeat(32)} ${"a".repeat(32)}`,
    "Copied this deployment's viewer key to the local clipboard.",
  ]) {
    await assert.rejects(
      signIn(input),
      (error) =>
        error instanceof Error &&
        error.message.startsWith("Paste only the 64-character") &&
        (!input.trim() || !error.message.includes(input)),
    );
  }
  assert.equal(calls, 0);
});

test("rejects an executable block and malformed persistent restrictions", () => {
  assert.equal(
    validReference({
      version: "response-v1",
      id,
      record_sha256: "a".repeat(64),
      effect: "BLOCK",
      executable: true,
      effective_action_sha256: "b".repeat(64),
      capability_revision: 0,
      approval_id: null,
    }),
    false,
  );
  assert.equal(
    validCapabilities({
      version: "capability-state-v1",
      requester_id: id,
      revision: 1,
      revoked_tools: ["invented_tool"],
      active_elapsed_ms: 0,
    }),
    false,
  );
});
test("authenticates with a header once and refuses contradictory application roles", async () => {
  let calls = 0;
  await assert.rejects(
    responseRequest(
      "http://localhost:8000",
      "/api/auth/me",
      "a".repeat(64),
      undefined,
      async (url, options) => {
        calls++;
        assert.equal(url, "http://localhost:8000/api/auth/me");
        assert.equal(
          ((options?.headers ?? {}) as Record<string, string>).Authorization,
          `Bearer ${"a".repeat(64)}`,
        );
        return new Response(
          JSON.stringify({
            id,
            username: "viewer",
            role: "VIEWER",
            can_run: true,
            can_review: false,
            can_reset: false,
          }),
        );
      },
    ),
  );
  assert.equal(calls, 1);
});
test("rejects keys in URLs and never exposes an upstream refusal body", async () => {
  await assert.rejects(
    responseRequest(
      "http://localhost:8000",
      "/api/approvals?key=secret",
      "a".repeat(64),
      undefined,
      async () => {
        assert.fail("Invalid path reached network");
      },
    ),
  );
  await assert.rejects(
    responseRequest(
      "http://localhost:8000",
      "/api/approvals",
      "a".repeat(64),
      undefined,
      async () => new Response("PRIVATE-ERROR-CONTENT", { status: 403 }),
    ),
    (e) => e instanceof Error && !e.message.includes("PRIVATE-ERROR-CONTENT"),
  );
});
