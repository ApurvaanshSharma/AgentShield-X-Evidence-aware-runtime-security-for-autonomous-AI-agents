import assert from "node:assert/strict";
import test from "node:test";
import { evidenceRequest, validGraph } from "../lib/provenance.ts";

// Synthetic response shapes for display guards; no run or detection is implied.
const session = "00000000-0000-4000-8000-000000000001";
const event = "00000000-0000-4000-8000-000000000002";
const graph = {
  status: "ready",
  session_id: session,
  generation: 1,
  authoritative: false,
  nodes: ["a", "b"].map((id) => ({
    id,
    kind: "EVENT",
    entity_id: event,
    session_id: session,
    label: "PROVIDER_STEP",
  })),
  edges: [
    {
      id: "edge",
      source: "a",
      target: "b",
      session_id: session,
      event_id: event,
      confidence: "RECORDED",
      basis: "PREPARED_PROVIDER_INPUT",
      relationship: "PREPARED_INPUT",
      timestamp: "2026-11-09T10:00:00Z",
    },
  ],
  absence_reasons: ["SEMANTIC_INFLUENCE_NOT_ESTABLISHED"],
};

test("accepts recorded graph connections with their explicit basis", () => {
  assert.equal(validGraph(graph), true);
});
test("refuses cross-session nodes, dangling links and invented confidence", () => {
  for (const mutate of [
    (v: typeof graph) => {
      v.nodes[0].session_id = event;
    },
    (v: typeof graph) => {
      v.edges[0].target = "missing";
    },
    (v: typeof graph) => {
      v.edges[0].confidence = "PROVEN_INFLUENCE";
    },
    (v: typeof graph) => {
      v.nodes.push(v.nodes[0]);
    },
  ]) {
    const copy = structuredClone(graph);
    mutate(copy);
    assert.equal(validGraph(copy), false);
  }
});
test("degraded evidence requires an empty graph rather than a fabricated fallback", () => {
  assert.equal(validGraph({ ...graph, status: "degraded" }), false);
  assert.equal(validGraph({ ...graph, status: "degraded", nodes: [], edges: [] }), true);
});
test("restricts evidence requests to local bounded read routes before fetching", async () => {
  let calls = 0;
  const fetcher = async () => {
    calls++;
    return new Response(JSON.stringify(graph));
  };
  for (const path of [
    "/api/graph/rebuild",
    "/api/incidents?cypher=DELETE",
    "/api/sessions/../../graph",
  ])
    await assert.rejects(evidenceRequest("http://localhost:8000", path, undefined, fetcher));
  await assert.rejects(
    evidenceRequest("https://example.com", `/api/sessions/${session}/graph`, undefined, fetcher),
  );
  assert.equal(calls, 0);
});
test("graph response must belong to the requested session and is fetched once", async () => {
  let calls = 0;
  const fetcher = async () => {
    calls++;
    return new Response(JSON.stringify(graph));
  };
  await evidenceRequest(
    "http://localhost:8000",
    `/api/sessions/${session}/graph`,
    undefined,
    fetcher,
  );
  await assert.rejects(
    evidenceRequest("http://localhost:8000", `/api/sessions/${event}/graph`, undefined, fetcher),
  );
  assert.equal(calls, 2);
});
test("finding display refuses a claimed match without actual witness references", async () => {
  await assert.rejects(
    evidenceRequest(
      "http://localhost:8000",
      "/api/incidents",
      undefined,
      async () =>
        new Response(
          JSON.stringify({
            items: [
              {
                id: event,
                session_id: session,
                claim: "OBSERVED_SEQUENCE_NOT_PROOF_OF_INTENT",
                patterns: [],
              },
            ],
          }),
        ),
    ),
  );
});
