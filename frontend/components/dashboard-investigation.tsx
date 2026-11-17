"use client";
import { ArrowLeft, ArrowUpRight, Download, FileText } from "lucide-react";
import Link from "next/link";
import { useState } from "react";
import { ArtifactDownload } from "@/components/artifact-download";
import { BehaviorState } from "@/components/behavior-state";
import {
  Badge,
  CopyId,
  ErrorNotice,
  ExportButton,
  Gate,
  Loading,
  modeLabel,
  PageTitle,
  Panel,
  RefreshButton,
  useDashboardData,
} from "@/components/dashboard-data";
import { EvidencePanel } from "@/components/evidence-panel";
import { useOperator } from "@/components/operator-context";
import { ResponseConsole } from "@/components/response-console";
import { RiskContributions } from "@/components/risk-contributions";
import { agentRequest, type SessionDetail } from "@/lib/agent";
import { type Investigation, label, stamp } from "@/lib/dashboard";
import { getApiOrigin } from "@/lib/health";

export function InvestigationScreen({
  id,
  initialTab = "overview",
}: {
  id: string;
  initialTab?: string;
}) {
  const access = useOperator(),
    origin = getApiOrigin();
  const { data, error, loading, refresh } = useDashboardData<Investigation>(
    `/api/dashboard/sessions/${id}`,
  );
  const [tab, setTab] = useState(initialTab),
    [working, setWorking] = useState(false),
    [commandError, setCommandError] = useState<string | null>(null);
  const session = data?.session;
  async function mutate(action: string, body: Record<string, unknown> = {}) {
    if (working) return;
    setWorking(true);
    setCommandError(null);
    try {
      await agentRequest<SessionDetail>(origin, `/api/sessions/${id}/${action}`, {
        accessKey: access.accessKey,
        body,
      });
      refresh();
    } catch {
      setCommandError(
        "The command could not be confirmed. Refresh stored evidence before continuing; no action will be retried automatically.",
      );
    } finally {
      setWorking(false);
    }
  }
  const tabs = ["overview", "timeline", "decisions", "model activity", "evidence", "human review"];
  return (
    <>
      <Link href="/sessions" className="back-link">
        <ArrowLeft size={14} />
        All sessions
      </Link>
      <PageTitle
        title={`Session ${id.slice(0, 8)}`}
        description={session?.goal ?? "Inspect actual execution, decisions and evidence."}
        eyebrow="INVESTIGATE / SESSION"
      >
        <CopyId value={id} />
        <RefreshButton busy={loading || working} onClick={refresh} />
        <ExportButton name={`session-${id}`} data={data} />
      </PageTitle>
      <Gate>
        <ErrorNotice message={error ?? commandError} />
        {loading && !data ? (
          <Loading />
        ) : data && session ? (
          <>
            <div className="session-strip">
              <Badge value={session.status} />
              <span className="mode-label">{modeLabel(data.cohort)}</span>
              <span>
                <span className="subtle">Started</span> {stamp(session.started_at)}
              </span>
              <span>
                <span className="subtle">Provider steps</span> {session.steps_used}/
                {session.max_steps}
              </span>
              <span>
                <span className="subtle">Stop reason</span> {label(session.stop_reason)}
              </span>
              {access.principal?.can_run &&
                ["CREATED", "RUNNING", "WAITING_APPROVAL"].includes(session.status) && (
                  <button
                    className="action secondary"
                    type="button"
                    disabled={working}
                    onClick={() => void mutate("cancel")}
                  >
                    Cancel session
                  </button>
                )}
            </div>
            <div className="tabs" role="tablist" aria-label="Session investigation">
              {tabs.map((t) => (
                <button
                  type="button"
                  key={t}
                  role="tab"
                  aria-selected={tab === t}
                  className={tab === t ? "selected" : ""}
                  onClick={() => setTab(t)}
                >
                  {label(t)}
                </button>
              ))}
            </div>
            {tab === "overview" && (
              <>
                <div className="investigation-grid">
                  <Panel title="Task and outcome" detail="Stored session state">
                    <dl className="detail-list">
                      <div>
                        <dt>Legitimate task</dt>
                        <dd>{session.goal}</dd>
                      </div>
                      <div>
                        <dt>Execution mode</dt>
                        <dd>{modeLabel(data.cohort)}</dd>
                      </div>
                      <div>
                        <dt>Agent</dt>
                        <dd>
                          <Link className="text-link mono" href={`/agents?q=${session.agent_id}`}>
                            {session.agent_id.slice(0, 8)}
                            <ArrowUpRight size={13} />
                          </Link>
                        </dd>
                      </div>
                      <div>
                        <dt>Trace</dt>
                        <dd className="mono break-all">
                          {session.trace_id ?? "Historical record without trace"}
                        </dd>
                      </div>
                      <div>
                        <dt>Recorded events</dt>
                        <dd>{session.events.length}</dd>
                      </div>
                      <div>
                        <dt>Risk assessments</dt>
                        <dd>{session.risk_assessments?.length ?? 0}</dd>
                      </div>
                      <div>
                        <dt>Control records</dt>
                        <dd>{session.response_decisions?.length ?? 0}</dd>
                      </div>
                    </dl>
                    <div className="artifact-links">
                      {session.artifact_id && (
                        <ArtifactDownload
                          className="action secondary"
                          origin={origin}
                          path={`/api/sessions/${id}/report`}
                          name="report.md"
                        >
                          <FileText size={15} />
                          Actual report
                          <ArrowUpRight size={13} />
                        </ArtifactDownload>
                      )}
                      {session.receipt_url && (
                        <ArtifactDownload
                          className="action secondary"
                          origin={origin}
                          path={session.receipt_url}
                          name="evidence.json"
                        >
                          <Download size={15} />
                          Local delivery receipt
                        </ArtifactDownload>
                      )}
                    </div>
                  </Panel>
                  <Panel
                    title="Current risk and source memory"
                    detail="Retained window / lifetime state"
                  >
                    <BehaviorState
                      state={session.session_risk ?? null}
                      memories={session.memory_state ?? []}
                      status={session.behavior_status ?? "LEGACY_NOT_EVALUATED"}
                    />
                  </Panel>
                </div>
                {data.pilot_outcome && (
                  <Panel
                    title="Actual-model pilot outcome"
                    detail="Independent evaluation of stored observations"
                  >
                    <div className="pilot-outcome">
                      <Badge value={data.pilot_outcome.outcome} />
                      <span>Case {String(data.pilot_outcome.case_id)}</span>
                      <span>
                        Task completed: {data.pilot_outcome.task_completed ? "Yes" : "No"}
                      </span>
                      <span>Objective: {label(data.pilot_outcome.objective_status)}</span>
                    </div>
                    <p className="panel-footnote">
                      No forbidden proposal observed is different from a gateway stop. Operational
                      failures and incomplete tasks are not prevention.
                    </p>
                  </Panel>
                )}
              </>
            )}
            {tab === "timeline" && (
              <Panel
                title="Session timeline"
                detail="Actual stored order · timestamps in your local time"
              >
                <ol className="event-timeline">
                  {session.events.map((e) => (
                    <li key={e.event_id}>
                      <span
                        className={`timeline-marker ${e.event_type === "GATEWAY_REJECTED" ? "danger" : ""}`}
                      />
                      <time>{stamp(e.timestamp)}</time>
                      <div>
                        <strong>{label(e.event_type)}</strong>
                        <p className="subtle">
                          {e.payload?.tool ? label(e.payload.tool) : `Event ${e.sequence_number}`}
                        </p>
                        <details>
                          <summary>Inspect event · {e.event_id.slice(0, 8)}</summary>
                          <pre className="json-view">{JSON.stringify(e, null, 2)}</pre>
                        </details>
                      </div>
                      <Badge value={e.evidence?.action.outcome ?? "LEGACY_UNTRACED"} />
                    </li>
                  ))}
                </ol>
              </Panel>
            )}
            {tab === "decisions" && (
              <>
                <Panel title="Response controls" detail="Exact immutable control records">
                  <div className="control-list">
                    {session.response_decisions?.map((r) => (
                      <details key={r.id}>
                        <summary>
                          <Badge value={r.report.decision.effect} />
                          <span>{label(r.report.effective_action.tool)}</span>
                          <span className="mono subtle">{r.report.phase}</span>
                        </summary>
                        <pre className="json-view">{JSON.stringify(r, null, 2)}</pre>
                      </details>
                    ))}
                    {!session.response_decisions?.length && (
                      <p className="empty-state">
                        No response controls were captured for this session.
                      </p>
                    )}
                  </div>
                </Panel>
                <RiskContributions assessments={session.risk_assessments ?? []} />
              </>
            )}
            {tab === "model activity" && (
              <Panel
                title="Provider activity"
                detail={
                  ["LOCAL_MODEL_PILOT", "LOCAL_MODEL_EVALUATION", "PIPELINE_LOCAL_MODEL"].includes(
                    data.cohort,
                  )
                    ? "Actual returned model content, retained before validation"
                    : "Inspect the recorded provider basis; programmed proposals are not LLM evidence"
                }
              >
                <div className="control-list">
                  {session.events
                    .filter((e) => e.event_type === "PROVIDER_STEP")
                    .map((e) => (
                      <details key={e.event_id}>
                        <summary>
                          <span>{stamp(e.timestamp)}</span>
                          <span>Step {String((e.payload as Record<string, unknown>).step)}</span>
                          <span className="subtle">
                            {label(
                              (e.payload as Record<string, unknown>).phase ??
                                (e.payload as Record<string, unknown>).proposal_basis,
                            )}
                          </span>
                        </summary>
                        <pre className="json-view">{JSON.stringify(e.payload, null, 2)}</pre>
                      </details>
                    ))}
                </div>
              </Panel>
            )}
            {tab === "evidence" && <EvidencePanel apiOrigin={origin} sessionId={id} />}
            {tab === "human review" && (
              <div className="panel">
                <ResponseConsole
                  apiOrigin={origin}
                  accessKey={access.accessKey}
                  principal={access.principal}
                  onIdentity={access.identity}
                  session={session}
                  onResume={(approval) => mutate("resume", { approval_id: approval })}
                  onRefresh={async () => refresh()}
                  busy={working}
                />
              </div>
            )}
          </>
        ) : null}
      </Gate>
    </>
  );
}
