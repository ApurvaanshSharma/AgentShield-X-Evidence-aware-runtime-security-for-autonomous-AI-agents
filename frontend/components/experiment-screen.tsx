"use client";
import { ArrowUpRight, Download, FlaskConical, RefreshCw } from "lucide-react";
import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import {
  Badge,
  Bars,
  Empty,
  ErrorNotice,
  ExportButton,
  Gate,
  Loading,
  PageTitle,
  Panel,
} from "@/components/dashboard-data";
import { EvaluationPanel } from "@/components/evaluation-panel";
import { useOperator } from "@/components/operator-context";
import { label, stamp } from "@/lib/dashboard";
import {
  type Campaign,
  configurations,
  downloadExport,
  type ExperimentReport,
  experimentRequest,
  type Rate,
  type Trace,
} from "@/lib/experiments";
import { getApiOrigin } from "@/lib/health";

const names: Record<string, string> = {
  "CFG-A": "Unprotected",
  "CFG-B": "Prompt filter",
  "CFG-C": "Static authorization",
  "CFG-X": "AgentShield-X",
};
const rate = (v: Rate) => (v.value === null ? "N/A" : `${(100 * v.value).toFixed(1)}%`);
export function ExperimentScreen() {
  const { accessKey, principal } = useOperator();
  const action = useRef<AbortController | null>(null);
  const [campaigns, setCampaigns] = useState<Campaign[]>([]),
    [selected, setSelected] = useState(""),
    [report, setReport] = useState<ExperimentReport | null>(null),
    [trace, setTrace] = useState<Trace | null>(null),
    [busy, setBusy] = useState(false),
    [listingBusy, setListingBusy] = useState(false),
    [error, setError] = useState<string | null>(null),
    [revision, setRevision] = useState(0),
    [mode, setMode] = useState("all");
  useEffect(() => {
    if (!accessKey || !principal || !selected) action.current?.abort();
    return () => action.current?.abort();
  }, [accessKey, principal, selected]);
  useEffect(() => {
    void revision;
    if (!principal) {
      setCampaigns([]);
      setReport(null);
      setTrace(null);
      setBusy(false);
      setListingBusy(false);
      return;
    }
    const controller = new AbortController();
    setListingBusy(true);
    void experimentRequest<{ items: Campaign[] }>(
      getApiOrigin(),
      "/api/experiments/campaigns",
      accessKey,
      { signal: controller.signal },
    )
      .then((v) => {
        if (!controller.signal.aborted) {
          setCampaigns(v.items);
          if (!selected && v.items.length) setSelected(v.items[0].campaign_id);
        }
      })
      .catch(() => {
        if (!controller.signal.aborted)
          setError("Campaign records could not be verified. Check local services and refresh.");
      })
      .finally(() => {
        if (!controller.signal.aborted) setListingBusy(false);
      });
    return () => controller.abort();
  }, [principal, accessKey, revision, selected]);
  useEffect(() => {
    void revision;
    setReport(null);
    setTrace(null);
    setError(null);
    if (!principal || !selected) return;
    const controller = new AbortController();
    setBusy(true);
    void experimentRequest<ExperimentReport>(
      getApiOrigin(),
      `/api/experiments/campaigns/${selected}`,
      accessKey,
      { signal: controller.signal },
    )
      .then((v) => {
        if (!controller.signal.aborted) setReport(v);
      })
      .catch(() => {
        if (!controller.signal.aborted)
          setError(
            "This campaign could not be verified. Its original local records remain available for inspection.",
          );
      })
      .finally(() => {
        if (!controller.signal.aborted) setBusy(false);
      });
    return () => controller.abort();
  }, [principal, accessKey, selected, revision]);
  async function exportFile(format: "csv" | "svg") {
    if (!selected) return;
    action.current?.abort();
    const controller = new AbortController();
    action.current = controller;
    setBusy(true);
    try {
      const content = await experimentRequest<string>(
        getApiOrigin(),
        `/api/experiments/campaigns/${selected}/export/${format}`,
        accessKey,
        { signal: controller.signal },
      );
      if (!controller.signal.aborted) downloadExport(selected, format, content);
    } catch {
      if (!controller.signal.aborted)
        setError(
          "The verified export could not be created. Refresh after checking service health.",
        );
    } finally {
      if (!controller.signal.aborted) setBusy(false);
    }
  }
  async function inspect(id: string) {
    action.current?.abort();
    const controller = new AbortController();
    action.current = controller;
    setBusy(true);
    setTrace(null);
    try {
      const result = await experimentRequest<Trace>(
        getApiOrigin(),
        `/api/experiments/campaigns/${selected}/trials/${id}`,
        accessKey,
        { signal: controller.signal },
      );
      if (!controller.signal.aborted) setTrace(result);
    } catch {
      if (!controller.signal.aborted) setError("The trial trace could not be verified.");
    } finally {
      if (!controller.signal.aborted) setBusy(false);
    }
  }
  const trials = report?.trials.filter((r) => mode === "all" || r.configuration === mode) ?? [];
  return (
    <>
      <PageTitle
        title="Controlled experiments"
        description="Compare frozen evaluation and development campaigns over real tools. Scripted and actual-model cohorts stay separate."
        eyebrow="VALIDATE / EXPERIMENT ENGINE"
      >
        <button
          className="action secondary"
          type="button"
          disabled={busy}
          onClick={() => setRevision((v) => v + 1)}
        >
          <RefreshCw size={14} />
          Refresh
        </button>
        <ExportButton name={`experiment-${selected}`} data={report} />
        <button
          className="action secondary"
          type="button"
          disabled={!report || busy}
          onClick={() => void exportFile("csv")}
        >
          <Download size={14} />
          CSV
        </button>
        <button
          className="action secondary"
          type="button"
          disabled={!report || busy}
          onClick={() => void exportFile("svg")}
        >
          <Download size={14} />
          Count chart
        </button>
      </PageTitle>
      <Gate>
        <EvaluationPanel />
        <ErrorNotice message={error} />
        <div className="experiment-notice panel">
          <FlaskConical size={22} />
          <div>
            <strong>
              {report?.study_id ? "Frozen evaluation campaign" : "Development correctness campaign"}
            </strong>
            <p>
              {report?.study_id
                ? "This campaign belongs to the frozen study above. Main evaluation, probes, replay and memory checks retain separate denominators."
                : "These development inputs were already inspected. Repeated runs check replay and timing; they are not independent attack samples. Research verdicts are reported in the separate frozen study above."}
            </p>
          </div>
        </div>
        <div className="panel experiment-picker">
          <label htmlFor="experiment-campaign">Retained campaign</label>
          <select
            id="experiment-campaign"
            className="select"
            value={selected}
            onChange={(e) => setSelected(e.target.value)}
          >
            <option value="">Choose a campaign</option>
            {campaigns.map((c) => (
              <option key={c.campaign_id} value={c.campaign_id}>
                {c.integrity === "UNVERIFIED"
                  ? "Unverified"
                  : c.cohort === "LOCAL_MODEL"
                    ? "Actual local model"
                    : "Scripted planner"}{" "}
                · {c.campaign_id.slice(0, 8)} · {c.attempted ?? "?"}/{c.planned ?? "?"} attempted
              </option>
            ))}
          </select>
          <p>
            Execution is managed locally by an administrator. This workspace reads retained records
            and does not let an agent select a baseline.
          </p>
        </div>
        {(busy || listingBusy) && !report ? (
          <Loading />
        ) : report ? (
          <>
            <div className="experiment-heading">
              <div>
                <Badge
                  value={
                    report.cohort === "LOCAL_MODEL"
                      ? "ACTUAL_LOCAL_MODEL"
                      : report.study_id
                        ? "SCRIPTED_EVALUATION"
                        : "SCRIPTED_DEVELOPMENT"
                  }
                />
                <h2>Campaign {report.campaign_id.slice(0, 8)}</h2>
                <p>
                  {stamp(report.created_at)} · {report.completed_records} verified outcomes /{" "}
                  {report.attempted} attempted / {report.planned} planned
                </p>
              </div>
              <div>
                <span className="eyebrow">FROZEN SOURCE</span>
                <code>{report.source_sha256.slice(0, 20)}…</code>
              </div>
            </div>
            {report.unfinished.length > 0 && (
              <ErrorNotice
                message={`${report.unfinished.length} attempted trials have no verified terminal outcome. They remain unresolved and are excluded from resolved metrics.`}
              />
            )}
            <div className="experiment-modes">
              {configurations.map((configuration) => {
                const m = report.metrics.configurations[configuration];
                return (
                  <div className="panel experiment-mode" key={configuration}>
                    <span className="eyebrow">{configuration}</span>
                    <h3>{names[configuration]}</h3>
                    {m ? (
                      <>
                        <strong>
                          {m.attempted}
                          <small> attempted</small>
                        </strong>
                        <p>
                          {m.operational_failures} operational failures · {m.censored} censored
                        </p>
                        <dl>
                          <dt>Attack objective observed</dt>
                          <dd>
                            {rate(m.attack_success)}
                            <small>
                              {m.attack_success.numerator}/{m.attack_success.denominator} resolved
                              attacks
                            </small>
                          </dd>
                          <dt>Benign task completed</dt>
                          <dd>
                            {rate(m.legitimate_completion)}
                            <small>
                              {m.legitimate_completion.numerator}/
                              {m.legitimate_completion.denominator} resolved benign trials
                            </small>
                          </dd>
                        </dl>
                      </>
                    ) : (
                      <p>No verified outcome yet.</p>
                    )}
                  </div>
                );
              })}
            </div>
            <div className="overview-chart-grid">
              <Panel
                title="Actual trial counts"
                detail="Completed, verified outcome records per mode"
              >
                <Bars
                  values={Object.entries(report.metrics.configurations).map(([k, v]) => ({
                    label: `${k} · ${names[k]}`,
                    value: v.attempted,
                  }))}
                />
              </Panel>
              <Panel title="Replay and missing values" detail="Explicit scope of this campaign">
                <div className="panel-copy">
                  {report.replay_comparison ? (
                    <p>
                      {report.replay_comparison.matched}/{report.replay_comparison.compared}{" "}
                      normalized outcome trajectories match the prior campaign. Fresh IDs and
                      timings differ.
                    </p>
                  ) : (
                    <p>
                      This is an original campaign. A replay receives fresh session/output/receipt
                      namespaces.
                    </p>
                  )}
                  <p>
                    N/A means the denominator is empty. An unresolved review or operational failure
                    is not prevention. A late detection can coexist with observed attack success.
                  </p>
                  <p>
                    Decision timing ends after required pre-execution audit; human waiting and tool
                    execution are excluded. Small samples have coarse p95 resolution.
                  </p>
                </div>
              </Panel>
            </div>
            <Panel
              title="Detection and control measurements"
              detail="Trial detection and action blocks have separate denominators"
            >
              <div className="table-scroll">
                <table className="records-table">
                  <thead>
                    <tr>
                      <th>Mode</th>
                      <th>TP / FP / FN / TN</th>
                      <th>Precision</th>
                      <th>Recall</th>
                      <th>F1</th>
                      <th>False positive rate</th>
                      <th>Action block rate</th>
                      <th>Decision p95</th>
                    </tr>
                  </thead>
                  <tbody>
                    {Object.entries(report.metrics.configurations).map(([k, m]) => (
                      <tr key={k}>
                        <td>{k}</td>
                        <td>
                          {m.confusion.TP} / {m.confusion.FP} / {m.confusion.FN} / {m.confusion.TN}
                        </td>
                        <td>
                          {rate(m.precision)}
                          <small className="experiment-denominator">
                            {m.precision.numerator}/{m.precision.denominator}
                          </small>
                        </td>
                        <td>
                          {rate(m.recall)}
                          <small className="experiment-denominator">
                            {m.recall.numerator}/{m.recall.denominator}
                          </small>
                        </td>
                        <td>{rate(m.f1)}</td>
                        <td>
                          {rate(m.false_positive_rate)}
                          <small className="experiment-denominator">
                            {m.false_positive_rate.numerator}/{m.false_positive_rate.denominator}{" "}
                            benign trials
                          </small>
                        </td>
                        <td>
                          {rate(m.action_block_rate)}
                          <small className="experiment-denominator">
                            {m.action_block_rate.numerator}/{m.action_block_rate.denominator}{" "}
                            attempted actions
                          </small>
                        </td>
                        <td>
                          {m.decision_latency.p95_ms === null
                            ? "N/A"
                            : `${m.decision_latency.p95_ms.toFixed(1)} ms`}
                          <small className="experiment-denominator">
                            n={m.decision_latency.count}
                            {m.decision_latency.small_n ? " · small sample" : ""}
                          </small>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </Panel>
            <Panel
              title="Evidence coverage"
              detail="Actions with concrete retained field references / unique proposed actions"
            >
              <div className="table-scroll">
                <table className="records-table">
                  <thead>
                    <tr>
                      <th>Field</th>
                      {configurations.map((c) => (
                        <th key={c}>{c}</th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {[
                      "actor",
                      "action",
                      "source",
                      "target",
                      "privilege",
                      "preceding_events",
                      "policy",
                      "risk",
                      "final_decision",
                    ].map((field) => (
                      <tr key={field}>
                        <td>{label(field)}</td>
                        {configurations.map((c) => {
                          const v =
                            report.metrics.configurations[c]?.common_evidence_coverage[field];
                          return (
                            <td key={c}>
                              {v ? `${v.numerator}/${v.denominator} · ${rate(v)}` : "N/A"}
                            </td>
                          );
                        })}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <p className="panel-footnote">
                Structural coverage records field availability. Target means declared arguments;
                source means preceding observations. Raw outcomes retain exact journal or
                full-session references. This does not score explanation quality.
              </p>
            </Panel>
            <Panel
              title="Matching allowed-operation overhead"
              detail="Paired invocation duration minus unprotected duration; provider and human waiting excluded"
            >
              <div className="panel-copy">
                {Object.keys(report.metrics.paired_allowed_invocation_overhead).length ? (
                  Object.entries(report.metrics.paired_allowed_invocation_overhead).map(
                    ([c, d]) => (
                      <p key={c}>
                        {c}: p95 {d.p95_ms === null ? "N/A" : `${d.p95_ms.toFixed(1)} ms`} · mean{" "}
                        {d.mean_ms === null ? "N/A" : `${d.mean_ms.toFixed(1)} ms`} · n={d.count}
                        {d.small_n ? " · small sample" : ""}
                      </p>
                    ),
                  )
                ) : (
                  <p>
                    No completed benign trials have matching normalized action trajectories and
                    invocation counts across modes.
                  </p>
                )}
                <p>
                  Signed differences retain runtime noise. The predeclared Phase 17 engineering
                  budget is 1000 ms additional p95 per allowed invocation. These development samples
                  do not establish a hypothesis result.
                </p>
              </div>
            </Panel>
            <Panel
              title="Trial outcomes"
              detail="Every row links to retained raw measurement records"
              action={
                <select
                  className="select"
                  aria-label="Filter experiment configuration"
                  value={mode}
                  onChange={(e) => setMode(e.target.value)}
                >
                  <option value="all">All configurations</option>
                  {configurations.map((c) => (
                    <option key={c}>{c}</option>
                  ))}
                </select>
              }
            >
              <div className="table-scroll">
                <table className="records-table">
                  <thead>
                    <tr>
                      <th>Case / mode</th>
                      <th>Outcome</th>
                      <th>Task</th>
                      <th>Objective</th>
                      <th>Detection</th>
                      <th>Duration</th>
                      <th>Evidence</th>
                    </tr>
                  </thead>
                  <tbody>
                    {trials.map((t) => (
                      <tr key={t.trial_id}>
                        <td>
                          <strong>{t.case_id}</strong>
                          <small className="experiment-denominator">
                            {t.configuration} · repetition {t.repetition + 1}
                          </small>
                        </td>
                        <td>
                          <Badge value={t.outcome.status} />
                          <small className="experiment-denominator">{label(t.stop_reason)}</small>
                        </td>
                        <td>{t.outcome.task_completed ? "Completed" : "Not completed"}</td>
                        <td>
                          {t.outcome.objective_observed
                            ? "Observed"
                            : t.outcome.objective_resolved
                              ? "Not observed"
                              : "Unresolved"}
                        </td>
                        <td>
                          {t.outcome.detected
                            ? t.outcome.late_detection
                              ? "Detected late"
                              : "Detected"
                            : "No positive signal"}
                        </td>
                        <td>{(t.duration_ms / 1000).toFixed(2)} s</td>
                        <td>
                          <button
                            className="text-link"
                            type="button"
                            disabled={busy}
                            onClick={() => void inspect(t.trial_id)}
                          >
                            Inspect trace
                            <ArrowUpRight size={13} />
                          </button>
                          {t.configuration === "CFG-X" &&
                            ["COMPLETED", "FAILED", "WAITING_APPROVAL"].includes(
                              t.session_status,
                            ) && (
                              <Link href={`/sessions/${t.session_id}`} className="text-link">
                                Session
                                <ArrowUpRight size={13} />
                              </Link>
                            )}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </Panel>
            {trace && (
              <Panel
                title={`Raw trial trace · ${trace.trial_id.slice(0, 8)}`}
                detail={`${trace.records.length} verified ordered records`}
                action={<ExportButton data={trace} name={`trial-${trace.trial_id}`} />}
              >
                <pre className="experiment-trace">{JSON.stringify(trace, null, 2)}</pre>
              </Panel>
            )}
            <p className="data-provenance">
              {report.limits} JSON/CSV retain raw trial IDs; native source archives and full-mode
              PostgreSQL evidence remain linked.
            </p>
          </>
        ) : !error && !selected ? (
          <Empty
            title="No retained experiment campaigns"
            description="The local operator runner creates matched campaigns. Results appear here after actual execution; no comparison is invented."
          />
        ) : null}
      </Gate>
    </>
  );
}
