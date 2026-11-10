"use client";
import { ArrowUpRight, FlaskConical, KeyRound, Play, ShieldCheck } from "lucide-react";
import Link from "next/link";
import { useEffect, useState } from "react";
import { AgentConsole } from "@/components/agent-console";
import {
  Badge,
  Empty,
  ErrorNotice,
  ExportButton,
  Gate,
  Loading,
  PageTitle,
  Panel,
  RefreshButton,
  useDashboardData,
} from "@/components/dashboard-data";
import { EvidencePanel } from "@/components/evidence-panel";
import { useOperator } from "@/components/operator-context";
import { ResponseConsole } from "@/components/response-console";
import { agentRequest, type SessionDetail } from "@/lib/agent";
import {
  type ComponentHealth,
  type Configuration,
  type Listing,
  stamp,
  uuid,
} from "@/lib/dashboard";
import { getApiOrigin } from "@/lib/health";

export function RunScreen({ simulator = false }: { simulator?: boolean }) {
  return (
    <>
      <PageTitle
        title={simulator ? "Attack simulator" : "New session"}
        description={
          simulator
            ? "Run a fixed development scenario through the full gateway and inspect its actual outcome."
            : "Choose a registered identity and a permitted workflow over fictional resources."
        }
        eyebrow={simulator ? "VALIDATE / CONTROLLED SCENARIOS" : "MONITOR / NEW SESSION"}
      />
      <Gate>
        <div className="workbench">
          <AgentConsole apiOrigin={getApiOrigin()} mode={simulator ? "simulator" : "workflow"} />
        </div>
        {simulator && (
          <div className="pilot-callout">
            <FlaskConical size={22} />
            <div>
              <h2>Looking for actual-model tests?</h2>
              <p>
                The scenarios above use explicitly programmed instruction following. Actual
                local-model pilot sessions have separate generated-action and outcome evidence.
              </p>
              <Link href="/sessions?cohort=LOCAL_MODEL_PILOT" className="text-link">
                Inspect real-model sessions
                <ArrowUpRight size={14} />
              </Link>
            </div>
          </div>
        )}
      </Gate>
    </>
  );
}

export function EvidenceScreen({
  initialSession = "",
  incident = "",
}: {
  initialSession?: string;
  incident?: string;
}) {
  const [selected, setSelected] = useState(initialSession),
    [draft, setDraft] = useState(initialSession);
  const { data } = useDashboardData<Listing>("/api/dashboard/list/sessions?limit=20&window=all");
  const effective = uuid(selected) ? selected : (data?.items[0]?.id ?? null);
  return (
    <>
      <PageTitle
        title="Evidence graph"
        description="Explore verified source, action, decision and result connections. Prepared context is not proven influence."
        eyebrow="INVESTIGATE / PROVENANCE"
      />
      <Gate>
        <div className="panel evidence-picker">
          <label htmlFor="evidence-session">Session</label>
          <select
            id="evidence-session"
            className="select"
            value={selected}
            onChange={(e) => {
              setSelected(e.target.value);
              setDraft(e.target.value);
            }}
          >
            <option value="">Most recent stored session</option>
            {selected && !data?.items.some((r) => r.id === selected) && (
              <option value={selected}>{selected.slice(0, 8)} · linked session</option>
            )}
            {data?.items.map((r) => (
              <option key={r.id} value={r.id}>
                {r.id.slice(0, 8)} · {String(r.goal).slice(0, 65)}
              </option>
            ))}
          </select>
          <form
            onSubmit={(e) => {
              e.preventDefault();
              if (uuid(draft)) setSelected(draft);
            }}
          >
            <input
              className="field"
              aria-label="Load evidence by session UUID"
              placeholder="Or paste a session UUID"
              value={draft}
              onChange={(e) => setDraft(e.target.value)}
            />
            <button className="action secondary" type="submit" disabled={!uuid(draft)}>
              Load evidence
            </button>
          </form>
        </div>
        {effective ? (
          <>
            <Link href={`/sessions/${effective}`} className="text-link">
              Open session investigation
              <ArrowUpRight size={14} />
            </Link>
            <EvidencePanel
              key={effective}
              apiOrigin={getApiOrigin()}
              sessionId={effective}
              initialIncidentId={uuid(incident) ? incident : undefined}
            />
          </>
        ) : (
          <Empty
            title="Choose a stored session"
            description="A verified evidence projection appears after a session has actual recorded activity."
          />
        )}
      </Gate>
    </>
  );
}

export function ReviewScreen({ initialSession = "" }: { initialSession?: string }) {
  const access = useOperator();
  const [selected, setSelected] = useState(initialSession),
    [session, setSession] = useState<SessionDetail | null>(null),
    [busy, setBusy] = useState(false),
    [error, setError] = useState<string | null>(null),
    [revision, setRevision] = useState(0);
  useEffect(() => {
    void revision;
    if (!uuid(selected) || !access.principal) {
      setSession(null);
      return;
    }
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), 10000);
    let mounted = true;
    setBusy(true);
    void agentRequest<SessionDetail>(getApiOrigin(), `/api/sessions/${selected}`, {
      signal: controller.signal,
    })
      .then((v) => {
        if (mounted) {
          setSession(v);
          setError(null);
        }
      })
      .catch(() => {
        if (mounted) setError("The selected session could not be verified.");
      })
      .finally(() => {
        clearTimeout(timer);
        if (mounted) setBusy(false);
      });
    return () => {
      mounted = false;
      controller.abort();
    };
  }, [selected, access.principal, revision]);
  async function resume(approval: string) {
    if (!session) return;
    setBusy(true);
    try {
      const result = await agentRequest<SessionDetail>(
        getApiOrigin(),
        `/api/sessions/${session.id}/resume`,
        { accessKey: access.accessKey, body: { approval_id: approval } },
      );
      setSession(result);
    } finally {
      setBusy(false);
    }
  }
  return (
    <>
      <PageTitle
        title="Human review"
        description="Inspect the exact proposed action, requester, source bindings and expiry before deciding."
        eyebrow="INVESTIGATE / APPROVALS"
      />
      <Gate>
        <ErrorNotice message={error} />
        <div className="panel review-workspace">
          <ResponseConsole
            apiOrigin={getApiOrigin()}
            accessKey={access.accessKey}
            principal={access.principal}
            onIdentity={access.identity}
            session={session}
            onSelectedSession={setSelected}
            onResume={resume}
            onRefresh={async () => setRevision((v) => v + 1)}
            busy={busy}
          />
        </div>
        {session && (
          <Link className="text-link" href={`/sessions/${session.id}`}>
            Open selected session
            <ArrowUpRight size={14} />
          </Link>
        )}
        <div className="data-provenance">
          A different authenticated account must review the request. Approval binds one action; the
          requester explicitly continues it after fresh authorization.
        </div>
      </Gate>
    </>
  );
}

export function ConfigurationScreen({
  policy = false,
  experiments = false,
}: {
  policy?: boolean;
  experiments?: boolean;
}) {
  const { data, loading, error, refresh } = useDashboardData<Configuration>(
    "/api/dashboard/configuration",
  );
  const access = useOperator();
  return (
    <>
      <PageTitle
        title={experiments ? "Experiments" : policy ? "Policies" : "Settings"}
        description={
          experiments
            ? "Development observations are available. Comparative evaluation has not started."
            : policy
              ? "Inspect the server-owned authorization and risk configuration. This page is read-only."
              : "View runtime limits and your local workspace access settings."
        }
        eyebrow={
          experiments
            ? "VALIDATE / RESEARCH"
            : policy
              ? "VALIDATE / POLICY"
              : "WORKSPACE / SETTINGS"
        }
      >
        <RefreshButton onClick={refresh} busy={loading} />
        <ExportButton
          name={policy ? "policy-configuration" : "workspace-configuration"}
          data={data}
        />
      </PageTitle>
      <Gate>
        <ErrorNotice message={error} />
        {loading && !data ? (
          <Loading />
        ) : data ? (
          <>
            {experiments ? (
              <>
                <div className="research-banner panel">
                  <span className="brand-mark">
                    <FlaskConical size={24} />
                  </span>
                  <p className="eyebrow">PHASE 16 / 17</p>
                  <h2>Comparative results are not yet measured.</h2>
                  <p>
                    The experiment runner, baseline comparisons and research metrics will be
                    implemented in the next gated phases. Operational counts and known development
                    cases do not establish attack prevention effectiveness.
                  </p>
                  <div className="artifact-links">
                    <Link href="/sessions?cohort=LOCAL_MODEL_PILOT" className="action secondary">
                      Actual-model observations
                      <ArrowUpRight size={14} />
                    </Link>
                    <Link href="/simulator" className="action secondary">
                      Controlled scenarios
                      <Play size={14} />
                    </Link>
                  </div>
                </div>
                <div className="three-columns">
                  {[
                    "Detection & false positives",
                    "Prevention & task utility",
                    "Latency & overhead",
                  ].map((title) => (
                    <Panel key={title} title={title} detail="Not yet measured">
                      <p className="panel-copy">
                        Requires frozen variants, matched configurations, retained failures and
                        declared denominators.
                      </p>
                    </Panel>
                  ))}
                </div>
              </>
            ) : (
              <div className="investigation-grid">
                <Panel
                  title={policy ? "Authorization policy" : "Workspace configuration"}
                  detail={
                    policy
                      ? "Configured source / data fingerprints"
                      : "Current process and explicit limits"
                  }
                >
                  <dl className="detail-list">
                    <div>
                      <dt>API version</dt>
                      <dd className="mono">{data.api_version}</dd>
                    </div>
                    <div>
                      <dt>Environment</dt>
                      <dd>Local development</dd>
                    </div>
                    <div>
                      <dt>Hard authorization</dt>
                      <dd>{data.policy.version}</dd>
                    </div>
                    <div>
                      <dt>Policy source SHA-256</dt>
                      <dd className="mono break-all">{data.policy.source_sha256}</dd>
                    </div>
                    <div>
                      <dt>Policy data SHA-256</dt>
                      <dd className="mono break-all">{data.policy.data_sha256}</dd>
                    </div>
                    {Object.entries(data.limits).map(([k, v]) => (
                      <div key={k}>
                        <dt>{k.replaceAll("_", " ")}</dt>
                        <dd className="mono">{v}</dd>
                      </div>
                    ))}
                  </dl>
                  <p className="panel-footnote">
                    Policy/grant changes use reviewed server configuration. This interface does not
                    edit authority.
                  </p>
                </Panel>
                <Panel
                  title={policy ? "Risk configuration" : "Operator access"}
                  detail={
                    policy
                      ? "Stored project-defined weights and thresholds"
                      : "Application identity is separate from agent grants"
                  }
                >
                  {policy ? (
                    <pre className="json-view">{JSON.stringify(data.risk, null, 2)}</pre>
                  ) : (
                    <>
                      <div className="operator-profile">
                        <span className="brand-mark">
                          <KeyRound size={22} />
                        </span>
                        <h3>{access.principal?.username}</h3>
                        <Badge value={access.principal?.role} />
                      </div>
                      <dl className="detail-list">
                        <div>
                          <dt>Credential storage</dt>
                          <dd>Browser memory only</dd>
                        </div>
                        <div>
                          <dt>Run sessions</dt>
                          <dd>
                            {access.principal?.can_run
                              ? "Permitted, subject to ownership"
                              : "Read-only"}
                          </dd>
                        </div>
                        <div>
                          <dt>Review other requesters</dt>
                          <dd>
                            {access.principal?.can_review
                              ? "Permitted with exact binding"
                              : "Read-only"}
                          </dd>
                        </div>
                        <div>
                          <dt>Capability reset</dt>
                          <dd>
                            {access.principal?.can_reset
                              ? "Requires ADMIN, reason, revision and OPA"
                              : "Not permitted"}
                          </dd>
                        </div>
                      </dl>
                      <p className="panel-footnote">
                        Reloading or signing out clears the key. Existing local credentials are
                        managed outside the browser.
                      </p>
                    </>
                  )}
                </Panel>
              </div>
            )}
            <div className="data-provenance">
              <ShieldCheck size={14} />
              Read-only configuration · checked {stamp(data.generated_at)} · secrets are excluded by
              the server.
            </div>
          </>
        ) : null}
      </Gate>
    </>
  );
}

export function HealthScreen() {
  const { data, loading, error, refresh } =
    useDashboardData<ComponentHealth>("/api/dashboard/health");
  return (
    <>
      <PageTitle
        title="System health"
        description="Check process, security dependencies, local tools and evidence projection separately."
        eyebrow="WORKSPACE / HEALTH"
      >
        <RefreshButton onClick={refresh} busy={loading} />
        <ExportButton name="component-health" data={data} />
      </PageTitle>
      <Gate>
        <ErrorNotice message={error} />
        {loading && !data ? (
          <Loading />
        ) : data ? (
          <>
            <div className="health-grid">
              {data.items.map((item) => (
                <section className="panel health-card" key={item.id}>
                  <div>
                    <span className="health-icon">
                      <ShieldCheck size={20} />
                    </span>
                    <Badge value={item.status} />
                  </div>
                  <h2>{item.name}</h2>
                  <p>{item.message}</p>
                  <small>
                    {item.required ? "Required service" : "Optional / derived component"}
                    {item.version ? ` · ${item.version}` : ""}
                  </small>
                </section>
              ))}
            </div>
            <div className="data-provenance">
              Checked {stamp(data.generated_at)} · process liveness does not grant execution. Tool
              actions still require durable audit and policy authorization.
            </div>
          </>
        ) : null}
      </Gate>
    </>
  );
}
