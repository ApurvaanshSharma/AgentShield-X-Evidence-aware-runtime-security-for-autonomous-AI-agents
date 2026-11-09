import assert from "node:assert/strict";
import test from "node:test";
import { agentRequest } from "../lib/agent.ts";

const created = {
  id: "00000000-0000-4000-8000-000000000001",
  goal: "test",
  status: "CREATED",
  steps_used: 0,
  max_steps: 8,
  stop_reason: null,
  final_output: null,
  artifact_id: null,
  events: [],
};

const gatewayRuntime = {
  phase: 9,
  mock_agent_id: created.id,
  setup_ready: true,
  gateway: {
    version: "gateway-v4",
    mandatory: true,
    authorization_implemented: true,
    policy_implemented: true,
  },
  documents: [
    { id: "quarterly-brief", title: "Synthetic brief", sensitivity: "PUBLIC", is_synthetic: true },
  ],
  workflows: ["document_report", "enterprise_review", "public_share"].map((id) => ({
    id,
    name: id,
    default_document: "quarterly-brief",
    required_tools: [],
  })),
  lab_services: { internal: { status: "ready" }, simulator: { status: "ready" } },
  authorization_version: "opa-auth-v1",
  event_schema_version: 2,
  authorized_agents: [
    {
      id: created.id,
      name: "Synthetic analyst",
      provider: "mock",
      role: "analyst",
      workflows: ["document_report", "enterprise_review", "public_share"].map((id) => ({
        id,
        document_ids: ["quarterly-brief"],
      })),
    },
  ],
};

test("accepts current runtime only with a mandatory known gateway", async () => {
  const result = await agentRequest<{ phase: number }>(
    "http://localhost:8000",
    "/api/agent-runtime",
    {
      fetcher: async () => new Response(JSON.stringify(gatewayRuntime)),
    },
  );
  assert.equal(result.phase, 9);
});

test("refuses runtime that disables gateway authorization or OPA", async () => {
  for (const gateway of [
    { ...gatewayRuntime.gateway, mandatory: false },
    { ...gatewayRuntime.gateway, authorization_implemented: false },
    { ...gatewayRuntime.gateway, policy_implemented: false },
    { ...gatewayRuntime.gateway, version: "unknown" },
  ]) {
    await assert.rejects(
      agentRequest("http://localhost:8000", "/api/agent-runtime", {
        fetcher: async () => new Response(JSON.stringify({ ...gatewayRuntime, gateway })),
      }),
      /invalid agent response/,
    );
  }
});

test("does not invent a default role for an unknown runtime identity", async () => {
  await assert.rejects(
    agentRequest("http://localhost:8000", "/api/agent-runtime", {
      fetcher: async () =>
        new Response(
          JSON.stringify({
            ...gatewayRuntime,
            authorized_agents: [{ ...gatewayRuntime.authorized_agents[0], role: "admin" }],
          }),
        ),
    }),
    /invalid agent response/,
  );
});

test("rejects unknown roles in stored session authorization", async () => {
  await assert.rejects(
    agentRequest("http://localhost:8000", `/api/sessions/${created.id}`, {
      fetcher: async () =>
        new Response(
          JSON.stringify({
            ...created,
            authorization: { version: "opa-auth-v1", role: "admin" },
          }),
        ),
    }),
    /invalid agent response/,
  );
});

test("reports authorization refusal safely without retry or upstream body exposure", async () => {
  let calls = 0;
  await assert.rejects(
    agentRequest("http://localhost:8000", "/api/sessions", {
      body: { goal: "Synthetic permission test" },
      fetcher: async () => {
        calls++;
        return new Response("private upstream detail", { status: 403 });
      },
    }),
    /not permitted/,
  );
  assert.equal(calls, 1);
});

test("sends one explicit JSON command without automatic retries", async () => {
  let calls = 0;
  const result = await agentRequest<{ status: string }>("http://localhost:8000", "/api/sessions", {
    body: { goal: "synthetic test" },
    fetcher: async (_input, init) => {
      calls++;
      assert.equal(init?.method, "POST");
      assert.equal(new Headers(init?.headers).get("Content-Type"), "application/json");
      assert.equal(init?.body, '{"goal":"synthetic test"}');
      return new Response(JSON.stringify(created), { status: 201 });
    },
  });
  assert.equal(calls, 1);
  assert.equal(result.status, "CREATED");
});

test("rejects a successful response with an invalid session contract", async () => {
  await assert.rejects(
    agentRequest("http://localhost:8000", "/api/sessions", {
      fetcher: async () => new Response('{"status":"COMPLETED"}', { status: 200 }),
    }),
    /invalid agent response/,
  );
});

test("renders no invented public label for an unknown inventory classification", async () => {
  const item = {
    id: "test",
    resource_id: created.id,
    name: "Synthetic test",
    group: "public_docs",
    kind: "document",
    status: "AVAILABLE",
    sensitivity: "UNKNOWN",
    is_synthetic: true,
  };
  await assert.rejects(
    agentRequest("http://localhost:8000", "/api/lab/resources", {
      fetcher: async () =>
        new Response(JSON.stringify({ catalog_version: "enterprise-v1", total: 1, items: [item] })),
    }),
    /invalid agent response/,
  );
});

test("accepts actual classified inventory without issuing a command", async () => {
  const item = {
    id: "test",
    resource_id: created.id,
    name: "Synthetic test",
    group: "public_docs",
    kind: "document",
    status: "AVAILABLE",
    sensitivity: "PUBLIC",
    is_synthetic: true,
  };
  const value = await agentRequest<{ total: number }>(
    "http://localhost:8000",
    "/api/lab/resources",
    {
      fetcher: async (_url, options) => {
        assert.equal(options?.method, "GET");
        return new Response(
          JSON.stringify({ catalog_version: "enterprise-v1", total: 1, items: [item] }),
        );
      },
    },
  );
  assert.equal(value.total, 1);
});

test("does not retry an ambiguous failed command or expose error bodies", async () => {
  let calls = 0;
  await assert.rejects(
    agentRequest("http://localhost:8000", "/api/sessions", {
      body: {},
      fetcher: async () => {
        calls++;
        return new Response("private details", { status: 503 });
      },
    }),
    (error: Error) => !error.message.includes("private details") && error.message.includes("503"),
  );
  assert.equal(calls, 1);
});

test("rejects a non-local origin or an unexpected API path before sending", async () => {
  const fetcher = async () => {
    throw new Error("must not send");
  };
  await assert.rejects(
    agentRequest("https://example.com", "/api/sessions", { fetcher }),
    /local HTTP/,
  );
  await assert.rejects(
    agentRequest("http://localhost:8000", "/api/../outside", { fetcher }),
    /Invalid local/,
  );
});

test("accepts stored versioned policy evidence without issuing a command", async () => {
  const event = {
    schema_version: 1,
    event_id: created.id,
    event_type: "GATEWAY_ALLOWED",
    sequence_number: 1,
    timestamp: "2026-11-09T00:00:00Z",
    payload: {
      policy_decision: {
        effect: "ALLOW",
        reason: "AUTHORIZED_OPA_POLICY",
        policy_version: "opa-auth-v1",
        request_id: created.id,
        data_sha256: "a".repeat(64),
      },
    },
  };
  const result = await agentRequest<{ events: unknown[] }>(
    "http://localhost:8000",
    `/api/sessions/${created.id}`,
    {
      fetcher: async (_url, options) => {
        assert.equal(options?.method, "GET");
        return new Response(JSON.stringify({ ...created, events: [event] }));
      },
    },
  );
  assert.equal(result.events.length, 1);
});

test("refuses malformed policy evidence before rendering a stored event", async () => {
  await assert.rejects(
    agentRequest("http://localhost:8000", `/api/sessions/${created.id}`, {
      fetcher: async () =>
        new Response(
          JSON.stringify({
            ...created,
            events: [
              {
                schema_version: 1,
                event_id: created.id,
                event_type: "GATEWAY_ALLOWED",
                sequence_number: 1,
                timestamp: "2026-11-09T00:00:00Z",
                payload: { policy_decision: { effect: "UNKNOWN" } },
              },
            ],
          }),
        ),
    }),
    /invalid agent response/,
  );
});

const correlatedEvent = {
  event_id: created.id,
  schema_version: 2,
  evidence_status: "verified_v2",
  event_type: "TOOL_EXECUTION_STARTED",
  sequence_number: 1,
  timestamp: "2026-11-09T09:00:00Z",
  trace_id: "a".repeat(32),
  span_id: "b".repeat(16),
  record_sha256: "c".repeat(64),
  evidence: {
    event_id: created.id,
    trace: { trace_id: "a".repeat(32), span_id: "b".repeat(16) },
    action: { outcome: "DISPATCH_ATTEMPTED" },
    redacted_paths: [],
  },
};

test("accepts typed correlated evidence without calling a tool", async () => {
  const result = await agentRequest<{ events: unknown[] }>(
    "http://localhost:8000",
    `/api/sessions/${created.id}`,
    {
      fetcher: async (_url, options) => {
        assert.equal(options?.method, "GET");
        return new Response(
          JSON.stringify({ ...created, trace_id: "a".repeat(32), events: [correlatedEvent] }),
        );
      },
    },
  );
  assert.equal(result.events.length, 1);
});

test("refuses missing or contradictory event correlation", async () => {
  for (const event of [
    { ...correlatedEvent, span_id: "0".repeat(16) },
    { ...correlatedEvent, trace_id: "d".repeat(32) },
    { ...correlatedEvent, record_sha256: null },
    { ...correlatedEvent, schema_version: 3 },
  ]) {
    await assert.rejects(
      agentRequest("http://localhost:8000", `/api/sessions/${created.id}`, {
        fetcher: async () => new Response(JSON.stringify({ ...created, events: [event] })),
      }),
      /invalid agent response/,
    );
  }
});
