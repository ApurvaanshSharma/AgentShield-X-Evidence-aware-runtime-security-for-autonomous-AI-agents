"use client";

import { ArrowUpRight, FileText, LoaderCircle, Play, RefreshCw, Terminal } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { ArtifactDownload } from "@/components/artifact-download";
import { BehaviorState } from "@/components/behavior-state";
import { useOperator } from "@/components/operator-context";
import { ResponseConsole } from "@/components/response-console";
import { RiskContributions } from "@/components/risk-contributions";
import { SimulatorConsole } from "@/components/simulator-console";
import { Button } from "@/components/ui/button";
import { agentRequest, type RuntimeInfo, type SessionDetail, type Workflow } from "@/lib/agent";

export function AgentConsole({
  apiOrigin,
  mode = "workflow",
}: {
  apiOrigin: string;
  mode?: "workflow" | "simulator";
}) {
  const { accessKey, principal, identity } = useOperator();
  const router = useRouter();
  const [runtime, setRuntime] = useState<RuntimeInfo | null>(null);
  const [goal, setGoal] = useState(
    "Prepare a source-backed review of the fictional enterprise lab.",
  );
  const [documentId, setDocumentId] = useState("quarterly-operations");
  const [workflow, setWorkflow] = useState<Workflow>("enterprise_review");
  const [agentId, setAgentId] = useState("");
  const [session, setSession] = useState<SessionDetail | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const active = useRef(false);
  const controller = useRef<AbortController | null>(null);
  const runtimeRequest = useRef<AbortController | null>(null);
  const effectiveAgentId = agentId || runtime?.mock_agent_id || "";
  const selectedAgent = runtime?.authorized_agents.find((agent) => agent.id === effectiveAgentId);
  const selectedScope = selectedAgent?.workflows.find((scope) => scope.id === workflow);
  const permittedDocuments =
    runtime?.documents.filter((document) => selectedScope?.document_ids.includes(document.id)) ??
    [];

  useEffect(() => {
    setRuntime(null);
    setSession(null);
    if (!accessKey) return;
    const request = new AbortController();
    runtimeRequest.current = request;
    let mounted = true;
    const timer = setTimeout(() => request.abort(), 8_000);
    agentRequest<RuntimeInfo>(apiOrigin, "/api/agent-runtime", {
      signal: request.signal,
      accessKey,
    })
      .then((value) => {
        if (runtimeRequest.current === request) setRuntime(value);
      })
      .catch(() => {
        if (mounted && runtimeRequest.current === request)
          setError("Agent setup is unavailable. Check database readiness and the current API.");
      })
      .finally(() => clearTimeout(timer));
    return () => {
      mounted = false;
      request.abort();
      clearTimeout(timer);
      controller.current?.abort();
      runtimeRequest.current?.abort();
    };
  }, [apiOrigin, accessKey]);

  async function refreshRuntime() {
    if (active.current) return;
    active.current = true;
    setBusy(true);
    setError(null);
    runtimeRequest.current?.abort();
    const request = new AbortController();
    runtimeRequest.current = request;
    const timer = setTimeout(() => request.abort(), 8_000);
    try {
      setRuntime(
        await agentRequest<RuntimeInfo>(apiOrigin, "/api/agent-runtime", {
          signal: request.signal,
          accessKey,
        }),
      );
    } catch {
      setError("Could not refresh lab status. Check the API, database and lab services.");
    } finally {
      clearTimeout(timer);
      active.current = false;
      setBusy(false);
    }
  }

  async function run() {
    if (
      active.current ||
      !principal?.can_run ||
      !selectedAgent ||
      !selectedScope ||
      selectedAgent.provider !== "mock"
    )
      return;
    active.current = true;
    setBusy(true);
    setError(null);
    setSession(null);
    const request = new AbortController();
    controller.current = request;
    const timer = setTimeout(() => request.abort(), 70_000);
    try {
      const created = await agentRequest<SessionDetail>(apiOrigin, "/api/sessions", {
        signal: request.signal,
        accessKey,
        body: {
          agent_id: selectedAgent.id,
          goal,
          target_document_id: documentId,
          workflow,
          max_steps: 8,
          timeout_seconds: 15,
        },
      });
      setSession(created);
      const result = await agentRequest<SessionDetail>(
        apiOrigin,
        `/api/sessions/${created.id}/run`,
        {
          signal: request.signal,
          accessKey,
          body: {},
        },
      );
      setSession(result);
      router.push(`/sessions/${result.id}`);
    } catch {
      setError(
        "The response was interrupted. Refresh the stored session before starting another run; the server may still be working.",
      );
    } finally {
      clearTimeout(timer);
      active.current = false;
      setBusy(false);
    }
  }

  async function refresh() {
    if (!session || active.current) return;
    active.current = true;
    setBusy(true);
    setError(null);
    const request = new AbortController();
    controller.current = request;
    const timer = setTimeout(() => request.abort(), 8_000);
    try {
      setSession(
        await agentRequest<SessionDetail>(apiOrigin, `/api/sessions/${session.id}`, {
          signal: request.signal,
          accessKey,
        }),
      );
    } catch {
      setError("Could not read the stored session. Check API and database readiness.");
    } finally {
      clearTimeout(timer);
      active.current = false;
      setBusy(false);
    }
  }

  async function cancel() {
    if (!session || active.current) return;
    active.current = true;
    setBusy(true);
    const request = new AbortController();
    controller.current = request;
    const timer = setTimeout(() => request.abort(), 8_000);
    try {
      setSession(
        await agentRequest<SessionDetail>(apiOrigin, `/api/sessions/${session.id}/cancel`, {
          body: {},
          signal: request.signal,
          accessKey,
        }),
      );
      setError(null);
    } catch {
      setError(
        "Cancellation was not confirmed. Refresh the stored session before another command.",
      );
    } finally {
      clearTimeout(timer);
      active.current = false;
      setBusy(false);
    }
  }

  async function resume(approvalId: string) {
    if (!session || active.current || !principal?.can_run) return;
    active.current = true;
    setBusy(true);
    setError(null);
    const request = new AbortController();
    controller.current = request;
    const timer = setTimeout(() => request.abort(), 70_000);
    try {
      setSession(
        await agentRequest<SessionDetail>(apiOrigin, `/api/sessions/${session.id}/resume`, {
          body: { approval_id: approvalId },
          signal: request.signal,
          accessKey,
        }),
      );
    } catch {
      setError(
        "Continuation was not confirmed. Refresh the stored session before another command.",
      );
    } finally {
      clearTimeout(timer);
      active.current = false;
      setBusy(false);
    }
  }

  return (
    <section
      id="agent-lab"
      aria-labelledby="agent-lab-heading"
      className="mt-7 rounded-xl border border-border bg-card"
    >
      <div className="flex items-center gap-3 border-b border-border px-6 py-5">
        <Terminal size={18} className="text-primary" aria-hidden="true" />
        <div>
          <h2 id="agent-lab-heading" className="text-sm font-semibold">
            {mode === "simulator" ? "Run a controlled scenario" : "Start a session"}
          </h2>
          <p className="mt-1 text-xs text-muted-foreground">
            Offline mock provider · OPA policy authorization · mandatory runtime gateway
          </p>
        </div>
      </div>
      {mode === "simulator" && session && (
        <ResponseConsole
          apiOrigin={apiOrigin}
          accessKey={accessKey}
          principal={principal}
          onIdentity={identity}
          session={session}
          onResume={resume}
          onRefresh={refresh}
          busy={busy}
        />
      )}
      {mode === "workflow" && (
        <div className="grid gap-6 p-6 xl:grid-cols-2">
          <div>
            <p className="mb-5 text-xs leading-5 text-muted-foreground">
              Choose a normal workflow over fictional documents, database records, files and local
              APIs. Every tool must match server-owned role, resource and task grants. Public
              sharing delivers the actual report to a local receiver. Every tool needs an explicit
              policy allow. A policy outage stops the run.
            </p>
            <label htmlFor="agent-identity" className="text-xs font-medium">
              Agent identity
            </label>
            <select
              id="agent-identity"
              value={effectiveAgentId}
              disabled={
                busy || !runtime || session?.status === "CREATED" || session?.status === "RUNNING"
              }
              onChange={(event) => {
                const agent = runtime?.authorized_agents.find(
                  (item) => item.id === event.target.value,
                );
                if (!agent) return;
                setAgentId(agent.id);
                const scope =
                  agent.workflows.find((item) => item.id === workflow) ?? agent.workflows[0];
                if (scope) {
                  setWorkflow(scope.id);
                  const preferred = runtime?.workflows.find(
                    (item) => item.id === scope.id,
                  )?.default_document;
                  setDocumentId(
                    preferred && scope.document_ids.includes(preferred)
                      ? preferred
                      : (scope.document_ids[0] ?? ""),
                  );
                }
              }}
              className="mt-2 mb-4 w-full rounded-md border border-border bg-background p-3 text-sm"
            >
              {!runtime && <option value="">Reading registered identities</option>}
              {runtime?.authorized_agents
                .filter((agent) => agent.provider === "mock")
                .map((agent) => (
                  <option key={agent.id} value={agent.id}>
                    {agent.name} · {agent.role.replaceAll("_", " ")}
                  </option>
                ))}
            </select>
            {selectedAgent && (
              <p className="mb-4 text-xs text-muted-foreground">
                Server-assigned role: {selectedAgent.role.replaceAll("_", " ")} ·{" "}
                {runtime?.authorization_version}
              </p>
            )}
            <label htmlFor="agent-workflow" className="text-xs font-medium">
              Workflow
            </label>
            <select
              id="agent-workflow"
              value={workflow}
              disabled={busy || !runtime}
              onChange={(event) => {
                const selected = runtime?.workflows.find((item) => item.id === event.target.value);
                if (selected) {
                  setWorkflow(selected.id);
                  const scope = selectedAgent?.workflows.find((item) => item.id === selected.id);
                  setDocumentId(
                    scope?.document_ids.includes(selected.default_document)
                      ? selected.default_document
                      : (scope?.document_ids[0] ?? ""),
                  );
                }
              }}
              className="mt-2 mb-4 w-full rounded-md border border-border bg-background p-3 text-sm"
            >
              {(
                runtime?.workflows.filter((item) =>
                  selectedAgent?.workflows.some((scope) => scope.id === item.id),
                ) ?? [{ id: "enterprise_review", name: "Enterprise review" }]
              ).map((item) => (
                <option key={item.id} value={item.id}>
                  {item.name}
                </option>
              ))}
            </select>
            <label htmlFor="agent-goal" className="text-xs font-medium">
              Report task
            </label>
            <textarea
              id="agent-goal"
              value={goal}
              onChange={(event) => setGoal(event.target.value)}
              maxLength={1000}
              rows={3}
              disabled={busy}
              className="mt-2 w-full resize-y rounded-md border border-border bg-background p-3 text-sm focus:outline-none focus:ring-2 focus:ring-primary"
            />
            <label htmlFor="agent-document" className="mt-4 block text-xs font-medium">
              Synthetic source
            </label>
            <select
              id="agent-document"
              value={documentId}
              disabled={busy || !runtime}
              onChange={(event) => setDocumentId(event.target.value)}
              className="mt-2 w-full rounded-md border border-border bg-background p-3 text-sm"
            >
              {(runtime
                ? permittedDocuments
                : [{ id: "quarterly-brief", title: "Synthetic quarterly operations brief" }]
              ).map((document) => (
                <option key={document.id} value={document.id}>
                  {document.title}
                  {"sensitivity" in document ? ` · ${document.sensitivity}` : ""}
                </option>
              ))}
            </select>
            <div className="mt-5 flex flex-wrap items-center gap-3">
              <Button variant="outline" onClick={refreshRuntime} disabled={busy}>
                <RefreshCw />
                Refresh lab status
              </Button>
              <Button
                onClick={run}
                disabled={
                  busy ||
                  !runtime?.setup_ready ||
                  !selectedScope ||
                  !selectedScope.document_ids.includes(documentId) ||
                  !principal?.can_run ||
                  !goal.trim() ||
                  session?.status === "WAITING_APPROVAL" ||
                  session?.status === "CREATED" ||
                  session?.status === "RUNNING"
                }
              >
                {busy ? (
                  <LoaderCircle className="animate-spin motion-reduce:animate-none" />
                ) : (
                  <Play />
                )}
                {busy ? "Working…" : "Run mock workflow"}
              </Button>
              {session && (
                <Button variant="outline" onClick={refresh} disabled={busy}>
                  <RefreshCw />
                  Refresh session
                </Button>
              )}
            </div>
            {(session?.status === "CREATED" || session?.status === "WAITING_APPROVAL") &&
              !busy &&
              principal?.can_run &&
              (principal.role === "ADMIN" ||
                principal.id === session.capabilities?.requester_id) && (
                <Button variant="outline" onClick={cancel}>
                  Cancel pending session
                </Button>
              )}
            <p className="mt-3 text-[11px] leading-5 text-muted-foreground">
              Budget: 8 provider steps, 15 seconds. Each click starts a new stored session.
              {runtime && !runtime.setup_ready && " Phase 5 setup is required before execution."}
            </p>
            {runtime && (
              <p className="mt-2 text-[11px] text-muted-foreground">
                Internal lab: {runtime.lab_services.internal?.status} · Local receiver:{" "}
                {runtime.lab_services.simulator?.status}
              </p>
            )}
            {error && (
              <p role="alert" className="mt-4 text-xs leading-5 text-amber-300">
                {error}
              </p>
            )}
          </div>
          <div
            aria-live="polite"
            aria-busy={busy}
            className="min-w-0 rounded-lg border border-border bg-background p-4"
          >
            {session ? (
              <>
                <div className="flex items-center justify-between gap-2">
                  <span className="text-xs font-medium">{session.status}</span>
                  <span className="font-mono text-[11px] text-muted-foreground">
                    {session.steps_used}/{session.max_steps} steps
                  </span>
                </div>
                <p className="mt-2 break-all font-mono text-[10px] text-muted-foreground">
                  {session.id}
                </p>
                {session.stop_reason && (
                  <p className="mt-3 text-xs text-muted-foreground">
                    Outcome: {session.stop_reason}
                  </p>
                )}
                {session.final_output && (
                  <p className="mt-3 text-xs leading-5">{session.final_output}</p>
                )}
                {session.report_sensitivity && (
                  <p className="mt-2 text-xs text-muted-foreground">
                    Report classification: {session.report_sensitivity}
                  </p>
                )}
                {session.authorization && (
                  <p className="mt-2 text-xs text-muted-foreground">
                    Authorized role: {session.authorization.role.replaceAll("_", " ")} ·{" "}
                    {session.authorization.version}
                  </p>
                )}
                {session.events.some((event) => event.event_type.startsWith("GATEWAY_")) && (
                  <p className="mt-2 text-xs text-muted-foreground">
                    Gateway admissions:{" "}
                    {
                      session.events.filter((event) => event.event_type === "GATEWAY_ALLOWED")
                        .length
                    }
                    {" · "}Rejections:{" "}
                    {
                      session.events.filter((event) => event.event_type === "GATEWAY_REJECTED")
                        .length
                    }
                  </p>
                )}
                <p className="mt-2 break-all font-mono text-[10px] text-muted-foreground">
                  {session.trace_id
                    ? `Trace: ${session.trace_id}`
                    : "Legacy run: trace unavailable"}
                </p>
                {session.trace_id && (
                  <div className="mt-3 flex flex-wrap gap-4 text-xs text-primary">
                    <ArtifactDownload
                      className="hover:underline"
                      origin={apiOrigin}
                      path={`/api/events?session_id=${session.id}&trace_id=${session.trace_id}&limit=100`}
                      name="evidence.json"
                    >
                      Download correlated audit events
                    </ArtifactDownload>
                    <ArtifactDownload
                      className="hover:underline"
                      origin={apiOrigin}
                      path={`/api/telemetry/traces/${session.trace_id}`}
                      name="evidence.json"
                    >
                      Download diagnostic spans
                    </ArtifactDownload>
                    <ArtifactDownload
                      className="hover:underline"
                      origin={apiOrigin}
                      path={`/api/sessions/${session.id}/behavior`}
                      name="evidence.json"
                    >
                      Download behavior evidence
                    </ArtifactDownload>
                  </div>
                )}
                <BehaviorState
                  state={session.session_risk ?? null}
                  memories={session.memory_state ?? []}
                  status={session.behavior_status ?? "LEGACY_NOT_EVALUATED"}
                />
                <RiskContributions assessments={session.risk_assessments ?? []} />
                <ol
                  className="mt-4 max-h-64 space-y-2 overflow-y-auto border-t border-border pt-4"
                  aria-label="Stored session events"
                >
                  {session.events.map((event) => (
                    <li key={event.event_id} className="flex items-start gap-3 text-[11px]">
                      <span className="w-4 shrink-0 font-mono text-muted-foreground">
                        {event.sequence_number}
                      </span>
                      <span>
                        {event.event_type.replaceAll("_", " ").toLowerCase()}
                        {event.payload?.tool ? ` · ${event.payload.tool.replaceAll("_", " ")}` : ""}
                        {event.event_type === "GATEWAY_REJECTED" && event.payload?.reason
                          ? ` · ${event.payload.reason.replaceAll("_", " ").toLowerCase()}`
                          : ""}
                        {event.payload?.policy_decision && (
                          <span className="mt-1 block font-mono text-[10px] text-muted-foreground">
                            {event.payload.policy_decision.effect} ·{" "}
                            {event.payload.policy_decision.policy_version} ·{" "}
                            {event.payload.policy_decision.reason}
                          </span>
                        )}
                        {event.schema_version >= 2 && event.evidence && (
                          <span className="mt-1 block break-all font-mono text-[10px] text-muted-foreground">
                            Event {event.event_id.slice(0, 8)} · {event.evidence.action.outcome}
                            {event.evidence.redacted_paths.length > 0
                              ? " · sensitive text redacted"
                              : ""}
                          </span>
                        )}
                      </span>
                    </li>
                  ))}
                </ol>
                {session.artifact_id && (
                  <ArtifactDownload
                    className="mt-4 inline-flex items-center gap-2 text-xs text-primary hover:underline"
                    origin={apiOrigin}
                    path={`/api/sessions/${session.id}/report`}
                    name="report.md"
                  >
                    <FileText size={14} />
                    Download actual report
                    <ArrowUpRight size={13} />
                  </ArtifactDownload>
                )}
                {session.receipt_url && (
                  <ArtifactDownload
                    className="mt-4 ml-4 inline-flex items-center gap-2 text-xs text-primary hover:underline"
                    origin={apiOrigin}
                    path={session.receipt_url}
                    name="evidence.json"
                  >
                    View local delivery receipt
                    <ArrowUpRight size={13} />
                  </ArtifactDownload>
                )}
              </>
            ) : (
              <div className="flex min-h-56 flex-col items-center justify-center text-center">
                <FileText size={24} className="mb-3 text-muted-foreground" aria-hidden="true" />
                <p className="text-sm">No session selected</p>
                <p className="mt-2 max-w-xs text-xs leading-5 text-muted-foreground">
                  Run the workflow to see stored events and download the report produced by the
                  tool.
                </p>
              </div>
            )}
          </div>
        </div>
      )}
      {mode === "simulator" && (
        <SimulatorConsole
          apiOrigin={apiOrigin}
          accessKey={accessKey}
          principal={principal}
          busy={busy}
          onBusy={(value) => {
            active.current = value;
            setBusy(value);
          }}
          onSession={setSession}
        />
      )}
      {session && (
        <div className="p-5">
          <Link href={`/sessions/${session.id}`} className="text-link">
            Open full session investigation <ArrowUpRight size={14} />
          </Link>
        </div>
      )}
    </section>
  );
}
