"use client";

import { useState } from "react";
import { Button } from "@/components/ui/button";
import type { SessionDetail } from "@/lib/agent";
import { type Approval, normalizeAccessKey, type Principal, responseRequest } from "@/lib/response";

const inputClass = "mt-2 w-full rounded-md border border-border bg-background p-3 text-xs";

export function ResponseConsole({
  apiOrigin,
  accessKey,
  principal,
  onIdentity,
  session,
  onResume,
  onRefresh,
  busy,
  onSelectedSession,
}: {
  apiOrigin: string;
  accessKey: string;
  principal: Principal | null;
  onIdentity: (key: string, user: Principal | null) => void;
  session: SessionDetail | null;
  onResume: (approvalId: string) => Promise<void>;
  onRefresh: () => Promise<void>;
  busy: boolean;
  onSelectedSession?: (id: string) => void;
}) {
  const [draftKey, setDraftKey] = useState("");
  const [items, setItems] = useState<Approval[]>([]);
  const [selected, setSelected] = useState<Approval | null>(null);
  const [reason, setReason] = useState("");
  const [working, setWorking] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function command(action: () => Promise<void>) {
    if (working || busy) return;
    setWorking(true);
    setError(null);
    try {
      await action();
    } catch (e) {
      setError(
        e instanceof Error
          ? e.message
          : "The command could not be confirmed. Refresh before continuing.",
      );
    } finally {
      setWorking(false);
    }
  }
  async function loadQueue() {
    const value = await responseRequest<{ items: Approval[] }>(
      apiOrigin,
      "/api/approvals",
      accessKey,
    );
    setItems(value.items);
    const current =
      value.items.find((a) => a.id === session?.pending_approval_id) ??
      value.items.find((a) => a.id === selected?.id);
    setSelected(current ?? null);
  }
  async function decide(decision: "APPROVED" | "DENIED") {
    if (!selected) return;
    const value = await responseRequest<Approval>(
      apiOrigin,
      `/api/approvals/${selected.id}/review`,
      accessKey,
      { decision, reason, binding_sha256: selected.binding_sha256 },
    );
    setSelected(value);
    setItems((old) => old.map((a) => (a.id === value.id ? value : a)));
    setReason("");
    await onRefresh();
  }
  const own = principal?.role === "ADMIN" || principal?.id === session?.capabilities?.requester_id;
  const mayReview =
    principal?.can_review &&
    selected?.state === "PENDING" &&
    selected.requester_id !== principal.id;
  return (
    <section
      className="border-b border-border px-6 py-5"
      aria-label="Operator access and response controls"
    >
      <h3 className="text-sm font-medium">Operator access & human review</h3>
      {!principal ? (
        <form
          className="mt-3 flex flex-wrap items-end gap-3"
          onSubmit={(e) => {
            e.preventDefault();
            void command(async () => {
              const key = normalizeAccessKey(draftKey);
              const user = await responseRequest<Principal>(apiOrigin, "/api/auth/me", key);
              onIdentity(key, user);
              setDraftKey("");
              setItems([]);
              setSelected(null);
            });
          }}
        >
          <label className="min-w-48 flex-1 text-xs" htmlFor="operator-access-key">
            Local access key
            <input
              id="operator-access-key"
              type="password"
              autoComplete="off"
              spellCheck={false}
              value={draftKey}
              onChange={(e) => setDraftKey(e.target.value)}
              className={inputClass}
            />
          </label>
          <Button disabled={busy || working} type="submit">
            Sign in
          </Button>
          <p className="w-full text-[11px] text-muted-foreground">
            Use your private local key. Access stays in this page&apos;s memory; reloading signs you
            out.
          </p>
        </form>
      ) : (
        <>
          <div className="mt-3 flex flex-wrap items-center gap-3 text-xs">
            <span>
              Signed in: {principal.username} · {principal.role}
            </span>
            <Button
              variant="outline"
              disabled={busy || working}
              onClick={() => {
                onIdentity("", null);
                setItems([]);
                setSelected(null);
                setReason("");
                setError(null);
              }}
            >
              Sign out
            </Button>
            <Button
              variant="outline"
              disabled={busy || working}
              onClick={() => void command(loadQueue)}
            >
              Refresh review queue
            </Button>
          </div>
          {principal.role === "VIEWER" && (
            <p className="mt-3 text-xs text-muted-foreground">
              Viewer access can inspect reviews. Running, reviewing and resetting require an
              authorized operator.
            </p>
          )}
          <div className="mt-4 grid gap-4 lg:grid-cols-2">
            <div>
              <label htmlFor="approval-request" className="text-xs">
                Stored review requests · latest {items.length}
              </label>
              <select
                id="approval-request"
                className={inputClass}
                value={selected?.id ?? ""}
                onChange={(e) => {
                  const chosen = items.find((a) => a.id === e.target.value) ?? null;
                  setSelected(chosen);
                  if (chosen) onSelectedSession?.(chosen.session_id);
                  setReason("");
                }}
              >
                <option value="">Refresh the queue and select a request</option>
                {items.map((a) => (
                  <option key={a.id} value={a.id}>
                    {a.state} · {a.session_id.slice(0, 8)} · {a.canonical_proposal.tool}
                  </option>
                ))}
              </select>
              {selected && (
                <div className="mt-3 rounded-md border border-border p-3 text-xs">
                  <p className="font-medium">{selected.state} · exact customer query</p>
                  <p className="mt-2 break-all font-mono text-[10px]">
                    Session {selected.session_id}
                    <br />
                    Invocation {selected.invocation_id}
                    <br />
                    Action SHA-256 {selected.action_sha256}
                    <br />
                    Binding SHA-256 {selected.binding_sha256}
                  </p>
                  <pre className="mt-2 overflow-auto text-[11px]">
                    {JSON.stringify(selected.canonical_proposal, null, 2)}
                  </pre>
                  <p className="mt-2">
                    Risk {selected.risk_reference.score}/100 · capability revision{" "}
                    {selected.capability_revision}
                  </p>
                  <p className="mt-2">Expires {new Date(selected.expires_at).toLocaleString()}</p>
                  <p className="mt-2 text-muted-foreground">
                    {selected.sources.length} bound source observations · approval is single use.
                    The gateway rechecks policy and restrictions before execution.
                  </p>
                  {selected.review && (
                    <p className="mt-2">
                      Review: {selected.review.decision} · {selected.review.reviewer_role}
                      <br />
                      {selected.review.reason}
                    </p>
                  )}
                  {selected.requester_id === principal.id && selected.state === "PENDING" && (
                    <p className="mt-3 text-amber-300">
                      A different authenticated operator must review your request.
                    </p>
                  )}
                  <label htmlFor="approval-reason" className="mt-3 block">
                    Review reason
                  </label>
                  <textarea
                    id="approval-reason"
                    className={inputClass}
                    value={reason}
                    maxLength={1000}
                    onChange={(e) => setReason(e.target.value)}
                    disabled={!mayReview || working || busy}
                    placeholder="Explain your decision (at least 8 characters)"
                  />
                  <div className="mt-3 flex flex-wrap gap-3">
                    <Button
                      disabled={!mayReview || reason.trim().length < 8 || working || busy}
                      onClick={() => void command(() => decide("APPROVED"))}
                    >
                      Approve exact action
                    </Button>
                    <Button
                      variant="outline"
                      disabled={!mayReview || reason.trim().length < 8 || working || busy}
                      onClick={() => void command(() => decide("DENIED"))}
                    >
                      Deny action
                    </Button>
                  </div>
                </div>
              )}
            </div>
            <div className="text-xs">
              {session?.capabilities && (
                <>
                  <h4 className="font-medium">
                    Session controls · revision {session.capabilities.revision}
                  </h4>
                  <p className="mt-2">
                    Revoked tools: {session.capabilities.revoked_tools.join(", ") || "None"}
                  </p>
                  <p className="mt-2">
                    Active execution used:{" "}
                    {(session.capabilities.active_elapsed_ms / 1000).toFixed(2)} seconds. Human
                    waiting is excluded.
                  </p>
                  {session.status === "WAITING_APPROVAL" && (
                    <p className="mt-3 text-amber-300">
                      Paused before tool dispatch. Refresh the queue to inspect the exact request.
                      After independent approval, the requester explicitly continues it.
                    </p>
                  )}
                  {session.status === "WAITING_APPROVAL" && session.pending_approval_id && (
                    <Button
                      className="mt-3"
                      disabled={
                        !principal.can_run ||
                        !own ||
                        working ||
                        busy ||
                        selected?.id !== session.pending_approval_id ||
                        selected.state !== "APPROVED"
                      }
                      onClick={() =>
                        void command(() => onResume(session.pending_approval_id as string))
                      }
                    >
                      Continue approved action
                    </Button>
                  )}
                  {session.capabilities.revoked_tools.length > 0 && (
                    <>
                      <label className="mt-4 block" htmlFor="reset-reason">
                        Administrator reset reason
                      </label>
                      <input
                        id="reset-reason"
                        className={inputClass}
                        value={reason}
                        onChange={(e) => setReason(e.target.value)}
                        maxLength={1000}
                        disabled={!principal.can_reset || working || busy}
                      />
                      <Button
                        className="mt-3"
                        variant="outline"
                        disabled={
                          !principal.can_reset ||
                          session.status === "RUNNING" ||
                          reason.trim().length < 8 ||
                          working ||
                          busy
                        }
                        onClick={() =>
                          void command(async () => {
                            await responseRequest(
                              apiOrigin,
                              `/api/sessions/${session.id}/capabilities/reset`,
                              accessKey,
                              { reason, expected_revision: session.capabilities?.revision },
                            );
                            setReason("");
                            await onRefresh();
                          })
                        }
                      >
                        Reset session capabilities
                      </Button>
                      <p className="mt-2 text-muted-foreground">
                        Reset preserves risk and audit history and does not restart a stopped run.
                      </p>
                    </>
                  )}
                  <ol
                    className="mt-4 max-h-48 space-y-2 overflow-auto"
                    aria-label="Recorded response decisions"
                  >
                    {session.response_decisions?.map((r) => (
                      <li key={r.id}>
                        <span className="font-medium">{r.report.decision.effect}</span> ·{" "}
                        {r.report.effective_action.tool} · {r.report.phase.toLowerCase()}
                        <span className="block text-[10px] text-muted-foreground">
                          {r.report.decision.reason}
                        </span>
                      </li>
                    ))}
                  </ol>
                </>
              )}
            </div>
          </div>
        </>
      )}
      {error && (
        <p role="alert" className="mt-3 text-xs text-amber-300">
          {error}
        </p>
      )}
    </section>
  );
}
