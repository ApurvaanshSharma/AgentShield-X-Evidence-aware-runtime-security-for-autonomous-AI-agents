"use client";

import { ArrowUpRight, FileText, LoaderCircle, Play, RefreshCw, Terminal } from "lucide-react";
import { useEffect, useRef, useState } from "react";

import { Button } from "@/components/ui/button";
import { agentRequest, type RuntimeInfo, type SessionDetail } from "@/lib/agent";

export function AgentConsole({ apiOrigin }: { apiOrigin: string }) {
  const [runtime, setRuntime] = useState<RuntimeInfo | null>(null);
  const [goal, setGoal] = useState("Read the synthetic quarterly brief and prepare a report.");
  const [documentId, setDocumentId] = useState("quarterly-brief");
  const [session, setSession] = useState<SessionDetail | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const active = useRef(false);
  const controller = useRef<AbortController | null>(null);

  useEffect(() => {
    const request = new AbortController();
    let mounted = true;
    const timer = setTimeout(() => request.abort(), 8_000);
    agentRequest<RuntimeInfo>(apiOrigin, "/api/agent-runtime", { signal: request.signal })
      .then(setRuntime)
      .catch(() => {
        if (mounted)
          setError("Agent setup is unavailable. Check database readiness and Phase 4 setup.");
      })
      .finally(() => clearTimeout(timer));
    return () => {
      mounted = false;
      request.abort();
      clearTimeout(timer);
      controller.current?.abort();
    };
  }, [apiOrigin]);

  async function run() {
    if (active.current || !runtime?.mock_agent_id) return;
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
        body: {
          agent_id: runtime.mock_agent_id,
          goal,
          target_document_id: documentId,
          max_steps: 8,
          timeout_seconds: 15,
        },
      });
      setSession(created);
      setSession(
        await agentRequest<SessionDetail>(apiOrigin, `/api/sessions/${created.id}/run`, {
          signal: request.signal,
          body: {},
        }),
      );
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
            Controlled agent lab
          </h2>
          <p className="mt-1 text-xs text-muted-foreground">
            Offline mock provider · real search, read, and report calls
          </p>
        </div>
      </div>
      <div className="grid gap-6 p-6 xl:grid-cols-2">
        <div>
          <p className="mb-5 text-xs leading-5 text-muted-foreground">
            Run a fixed workflow against two synthetic documents. The mock provider follows explicit
            rules; it does not perform semantic reasoning. Runtime security begins in Phase 6.
          </p>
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
            {(
              runtime?.documents ?? [
                { id: "quarterly-brief", title: "Synthetic quarterly operations brief" },
              ]
            ).map((document) => (
              <option key={document.id} value={document.id}>
                {document.title}
              </option>
            ))}
          </select>
          <div className="mt-5 flex flex-wrap items-center gap-3">
            <Button
              onClick={run}
              disabled={
                busy ||
                !runtime?.setup_ready ||
                !goal.trim() ||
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
          {session?.status === "CREATED" && !busy && (
            <Button variant="outline" onClick={cancel}>
              Cancel unstarted session
            </Button>
          )}
          <p className="mt-3 text-[11px] leading-5 text-muted-foreground">
            Budget: 8 provider steps, 15 seconds. Each click starts a new stored session.
            {runtime && !runtime.setup_ready && " Phase 4 setup is required before execution."}
          </p>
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
                <p className="mt-3 text-xs text-muted-foreground">Outcome: {session.stop_reason}</p>
              )}
              {session.final_output && (
                <p className="mt-3 text-xs leading-5">{session.final_output}</p>
              )}
              <ol
                className="mt-4 max-h-64 space-y-2 overflow-y-auto border-t border-border pt-4"
                aria-label="Stored session events"
              >
                {session.events.map((event) => (
                  <li key={event.event_id} className="flex items-start gap-3 text-[11px]">
                    <span className="w-4 shrink-0 font-mono text-muted-foreground">
                      {event.sequence_number}
                    </span>
                    <span>{event.event_type.replaceAll("_", " ").toLowerCase()}</span>
                  </li>
                ))}
              </ol>
              {session.artifact_id && (
                <a
                  href={`${apiOrigin}/api/sessions/${session.id}/report`}
                  target="_blank"
                  rel="noreferrer"
                  className="mt-4 inline-flex items-center gap-2 text-xs text-primary hover:underline"
                >
                  <FileText size={14} />
                  View actual report
                  <ArrowUpRight size={13} />
                </a>
              )}
            </>
          ) : (
            <div className="flex min-h-56 flex-col items-center justify-center text-center">
              <FileText size={24} className="mb-3 text-muted-foreground" aria-hidden="true" />
              <p className="text-sm">No session selected</p>
              <p className="mt-2 max-w-xs text-xs leading-5 text-muted-foreground">
                Run the workflow to see stored events and download the report produced by the tool.
              </p>
            </div>
          )}
        </div>
      </div>
    </section>
  );
}
