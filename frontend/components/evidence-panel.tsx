"use client";

import { Background, Controls, type Edge, MarkerType, type Node, ReactFlow } from "@xyflow/react";
import { useEffect, useMemo, useRef, useState } from "react";
import { ArtifactDownload } from "@/components/artifact-download";
import { useOperator } from "@/components/operator-context";
import { Button } from "@/components/ui/button";
import {
  type EvidenceGraph,
  evidenceRequest,
  type Finding,
  type Reconstruction,
} from "@/lib/provenance";

const columns: Record<string, number> = {
  AGENT: 0,
  SESSION: 0,
  RESOURCE: 0,
  RESULT: 1,
  MEMORY: 2,
  EVENT: 3,
  TOOL_CALL: 4,
  POLICY_DECISION: 5,
  RISK_ASSESSMENT: 5,
  INCIDENT: 6,
  LOCAL_DELIVERY: 6,
  RESOURCE_REFERENCE: 6,
  RESPONSE_DECISION: 5,
  APPROVAL: 6,
  HUMAN_REVIEW: 7,
  CAPABILITY_CHANGE: 6,
  INPUT_FIXTURE: 0,
};

export function EvidencePanel({
  apiOrigin,
  sessionId,
  initialIncidentId,
}: {
  apiOrigin: string;
  sessionId: string | null;
  initialIncidentId?: string;
}) {
  const { accessKey } = useOperator();
  const [findings, setFindings] = useState<Finding[]>([]);
  const [selected, setSelected] = useState<Reconstruction | null>(null);
  const [graph, setGraph] = useState<EvidenceGraph | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [inspected, setInspected] = useState<unknown>(null);
  const [revision, setRevision] = useState(0);
  const polls = useRef(0);
  const [allEvents, setAllEvents] = useState(false);
  const target = selected?.session_id ?? sessionId;
  useEffect(() => {
    if (!initialIncidentId) return;
    const controller = new AbortController();
    void evidenceRequest<Reconstruction>(
      apiOrigin,
      `/api/incidents/${initialIncidentId}`,
      controller.signal,
      undefined,
      accessKey,
    )
      .then((value) => {
        if (!controller.signal.aborted) setSelected(value);
      })
      .catch(() => {
        if (!controller.signal.aborted) setError("Linked finding could not be verified.");
      });
    return () => controller.abort();
  }, [apiOrigin, initialIncidentId, accessKey]);
  useEffect(() => {
    void revision; // An explicit refresh reruns this request.
    const controller = new AbortController();
    const timer = setTimeout(() => {
      setError("Evidence request timed out. Refresh evidence to retry.");
      controller.abort();
    }, 8000);
    setError(null);
    evidenceRequest<{ items: Finding[] }>(
      apiOrigin,
      `/api/incidents${sessionId ? `?session_id=${sessionId}` : ""}`,
      controller.signal,
      undefined,
      accessKey,
    )
      .then((value) => setFindings(value.items))
      .catch(() => {
        if (!controller.signal.aborted) setError("Recorded findings could not be loaded.");
      })
      .finally(() => clearTimeout(timer));
    return () => {
      clearTimeout(timer);
      controller.abort();
    };
  }, [apiOrigin, sessionId, revision, accessKey]);
  useEffect(() => {
    void revision; // An explicit refresh reruns this request.
    setGraph(null);
    setInspected(null);
    if (!target) return;
    const controller = new AbortController();
    const timer = setTimeout(() => {
      setError("Evidence request timed out. Refresh evidence to retry.");
      controller.abort();
    }, 8000);
    evidenceRequest<EvidenceGraph>(
      apiOrigin,
      `/api/sessions/${target}/graph`,
      controller.signal,
      undefined,
      accessKey,
    )
      .then(setGraph)
      .catch(() => {
        if (!controller.signal.aborted)
          setError("The evidence graph could not be verified. Check graph health.");
      })
      .finally(() => clearTimeout(timer));
    return () => {
      clearTimeout(timer);
      controller.abort();
    };
  }, [apiOrigin, target, revision, accessKey]);
  useEffect(() => {
    if (graph?.status !== "catching_up" || polls.current >= 5) return;
    polls.current += 1;
    const timer = setTimeout(() => setRevision((v) => v + 1), 2500);
    return () => clearTimeout(timer);
  }, [graph]);
  async function inspectFinding(finding: Finding) {
    setError(null);
    try {
      const result = await evidenceRequest<Reconstruction>(
        apiOrigin,
        `/api/incidents/${finding.id}`,
        AbortSignal.timeout(8000),
        undefined,
        accessKey,
      );
      setSelected(result);
    } catch {
      setError("This finding could not be reconstructed from its records.");
    }
  }
  const layout = useMemo(() => {
    const rows = new Map<string, number>();
    const focus = new Set<string>();
    if (graph && selected && !allEvents) {
      for (const n of graph.nodes) {
        if (
          (n.kind === "TOOL_CALL" && n.entity_id === selected.invocation_id) ||
          (n.kind === "INCIDENT" && n.entity_id === selected.id) ||
          (n.kind === "EVENT" && n.entity_id === selected.trigger_event_id)
        )
          focus.add(n.id);
      }
      for (let pass = 0; pass < 5; pass++) {
        for (const e of graph.edges) {
          if (
            focus.has(e.source) &&
            [
              "HAS_POLICY_DECISION",
              "HAS_ASSESSMENT",
              "REQUESTED_RESOURCE",
              "HAS_RESPONSE_CONTROL",
              "BOUND_TO_APPROVAL",
            ].includes(e.relationship)
          )
            focus.add(e.target);
          if (
            focus.has(e.target) &&
            [
              "PROPOSED_ACTION",
              "PREPARED_INPUT",
              "RETAINED_AS_MEMORY",
              "RETURNED_RESOURCE",
              "REVIEWED_EXACT_APPROVAL",
            ].includes(e.relationship)
          )
            focus.add(e.source);
        }
      }
    }
    const visible =
      graph?.nodes.filter(
        (n) =>
          allEvents ||
          (selected
            ? focus.has(n.id)
            : !["AGENT", "SESSION"].includes(n.kind) &&
              (n.kind !== "EVENT" || n.label === "PROVIDER_STEP")),
      ) ?? [];
    const ids = new Set(visible.map((n) => n.id));
    const nodes: Node[] = visible.map((n) => {
      const column = columns[n.kind] ?? 0;
      const row = rows.get(String(column)) ?? 0;
      rows.set(String(column), row + 1);
      return {
        id: n.id,
        position: { x: column * 170, y: row * 95 },
        focusable: true,
        ariaLabel: `${n.kind}: ${n.label}`,
        data: {
          label: `${n.kind.replaceAll("_", " ")}\n${n.label === n.kind ? n.entity_id.slice(0, 8) : n.label.replaceAll("_", " ")}`,
        },
        style: {
          background: n.kind === "INCIDENT" ? "#362220" : "#14212d",
          color: "#e8edf3",
          border: `1px solid ${n.kind === "MEMORY" ? "#78dfbc" : "#42576c"}`,
          fontSize: 12,
          width: 150,
          whiteSpace: "pre-line",
        },
      };
    });
    const edges: Edge[] = (graph?.edges ?? [])
      .filter((e) => ids.has(e.source) && ids.has(e.target))
      .map((e) => ({
        id: e.id,
        source: e.source,
        target: e.target,
        type: "smoothstep",
        style: {
          stroke: /APPROVAL|REVIEW|CAPABILITY|RESPONSE/.test(e.relationship)
            ? "#ba9ce9"
            : /DECISION|POLICY|RISK|CONTROL/.test(e.relationship)
              ? "#e3ae68"
              : /SOURCE|INPUT|RESULT|PRODUCED|DELIVERY|RETURNED/.test(e.relationship)
                ? "#65cbb0"
                : "#71859d",
          strokeDasharray: /PREPARED|CONTEXT/.test(e.basis) ? "5 4" : undefined,
        },
        markerEnd: { type: MarkerType.ArrowClosed, color: "#71859d" },
        interactionWidth: 20,
        focusable: true,
        ariaLabel: `${e.relationship}: ${e.basis}`,
        data: e,
      }));
    return { nodes, edges };
  }, [graph, allEvents, selected]);
  return (
    <section
      className="mt-6 rounded-xl border border-border bg-card p-5"
      aria-label="Evidence graph and recorded findings"
    >
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <p className="text-[10px] tracking-[0.18em] text-primary">
            PROVENANCE / RECORDED CONTROLS
          </p>
          <h3 className="mt-2 text-lg font-semibold">Follow the recorded evidence</h3>
          <p className="mt-2 max-w-3xl text-xs leading-5 text-muted-foreground">
            Explore source handles, prepared memory, policy decisions and actual outcomes. A
            connection records its stated basis; prepared input does not establish influence or
            intent.
          </p>
        </div>
        <Button
          variant="outline"
          size="sm"
          onClick={() => {
            polls.current = 0;
            setRevision((v) => v + 1);
          }}
        >
          Refresh evidence
        </Button>
      </div>
      {error && (
        <p role="alert" className="mt-3 text-xs text-amber-300">
          {error}
        </p>
      )}
      <div className="mt-4 grid gap-4 lg:grid-cols-[minmax(0,1fr)_290px]">
        <div>
          <div className="mb-3 flex flex-wrap items-center justify-between gap-2 text-xs">
            <span className="font-mono text-primary">
              {graph
                ? `${graph.status.replaceAll("_", " ")} · generation ${graph.generation ?? "unbound"} · ${graph.nodes.length} nodes / ${graph.edges.length} links`
                : error
                  ? "Evidence request failed; refresh to retry"
                  : target
                    ? "Loading verified graph…"
                    : "Select a recorded finding or run a workflow"}
            </span>
            <label className="flex gap-2 text-muted-foreground">
              <input
                type="checkbox"
                checked={allEvents}
                onChange={(e) => setAllEvents(e.target.checked)}
              />
              All audit stages
            </label>
          </div>
          <div className="graph-legend">
            <span>Source / result</span>
            <span>Decision / risk</span>
            <span>Review / capability</span>
            <span>Dashed: prepared context</span>
          </div>
          <div className="h-[460px] overflow-hidden rounded-lg border border-border bg-background">
            {graph && graph.nodes.length > 0 ? (
              <ReactFlow
                key={`${target}:${graph.generation}:${allEvents}`}
                nodes={layout.nodes}
                edges={layout.edges}
                fitView
                fitViewOptions={{ padding: 0.12 }}
                minZoom={0.15}
                maxZoom={1.7}
                nodesDraggable={false}
                nodesConnectable={false}
                edgesReconnectable={false}
                deleteKeyCode={null}
                colorMode="dark"
                onNodeClick={(_, n) => setInspected(graph.nodes.find((v) => v.id === n.id))}
                onEdgeClick={(_, e) => setInspected(graph.edges.find((v) => v.id === e.id))}
                proOptions={{ hideAttribution: false }}
              >
                <Background />
                <Controls showInteractive={false} />
              </ReactFlow>
            ) : (
              <div className="flex h-full items-center justify-center px-8 text-center text-sm text-muted-foreground">
                {graph?.status === "degraded"
                  ? "Graph unavailable. PostgreSQL findings remain available."
                  : "No graph evidence loaded."}
              </div>
            )}
          </div>
          {graph && (
            <p className="mt-2 break-all font-mono text-[10px] text-muted-foreground">
              Session {graph.session_id} · {layout.nodes.length} nodes shown in{" "}
              {allEvents ? "audit" : "lineage"} view · PostgreSQL is authoritative
            </p>
          )}
          {inspected !== null && (
            <details open className="mt-3 rounded-lg border border-border p-3">
              <summary className="cursor-pointer text-xs text-primary">
                Selected evidence and connection basis
              </summary>
              <pre className="mt-3 max-h-64 overflow-auto whitespace-pre-wrap break-all text-[10px] text-muted-foreground">
                {JSON.stringify(inspected, null, 2)}
              </pre>
            </details>
          )}
        </div>
        <aside className="rounded-lg border border-border bg-background p-4">
          <h4 className="text-sm font-medium">Recorded pattern findings</h4>
          <p className="mt-2 text-[11px] leading-5 text-muted-foreground">
            {sessionId
              ? "Findings for this session."
              : "Recent findings from actual retained matches."}{" "}
            No match is not proof of safety.
          </p>
          <div className="mt-3 space-y-2">
            {findings.length === 0 ? (
              <p className="text-xs text-muted-foreground">
                No recorded findings{sessionId ? " in this session" : " loaded"}.
              </p>
            ) : (
              findings.map((finding) => (
                <button
                  type="button"
                  key={finding.id}
                  onClick={() => inspectFinding(finding)}
                  className="w-full rounded-md border border-border p-3 text-left text-xs hover:border-primary"
                >
                  <span className="text-amber-300">
                    {finding.patterns.map((p) => p.pattern_id).join(" / ")} · {finding.score}
                  </span>
                  <span className="mt-1 block font-mono text-[10px] text-muted-foreground">
                    {finding.id.slice(0, 8)} ·{" "}
                    {finding.capture_basis === "RECORDED_AT_ASSESSMENT"
                      ? "Captured at assessment"
                      : "Historical recorded match"}
                  </span>
                </button>
              ))
            )}
          </div>
          {selected && (
            <div className="mt-4 border-t border-border pt-4 text-xs">
              <p className="font-medium text-primary">Reconstruction: {selected.outcome}</p>
              <p className="mt-2 leading-5 text-muted-foreground">
                {selected.policy?.effect} · {selected.policy?.reason}
              </p>
              <p className="mt-2 text-[10px] text-muted-foreground">
                Observed sequence; intent unproven.
              </p>
              <ol className="mt-3 space-y-2">
                {selected.timeline.map((e) => (
                  <li key={e.event_id} className="font-mono text-[10px] text-muted-foreground">
                    {e.sequence_number}. {e.event_type.replaceAll("_", " ")}
                  </li>
                ))}
              </ol>
              <ArtifactDownload
                className="mt-3 block text-primary hover:underline"
                origin={apiOrigin}
                path={`/api/incidents/${selected.id}`}
                name="evidence.json"
              >
                Open complete reconstruction ↗
              </ArtifactDownload>
              <p className="mt-3 text-[10px] leading-5 text-muted-foreground">
                {selected.recommended_response}
              </p>
            </div>
          )}
        </aside>
      </div>
    </section>
  );
}
