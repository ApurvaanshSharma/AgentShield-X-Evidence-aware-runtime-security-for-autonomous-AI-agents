"use client";
import Link from "next/link";
import { useEffect, useState } from "react";
import {
  Badge,
  Bars,
  ErrorNotice,
  ExportButton,
  Loading,
  Panel,
} from "@/components/dashboard-data";
import { useOperator } from "@/components/operator-context";
import { label, stamp } from "@/lib/dashboard";
import { evaluationRequest, type Study, type StudyIndex } from "@/lib/evaluation";
import { configurations, type Rate } from "@/lib/experiments";
import { getApiOrigin } from "@/lib/health";

const fraction = (r?: Rate | null) =>
  r
    ? `${r.value === null ? "N/A" : `${(100 * r.value).toFixed(1)}%`} (${r.numerator}/${r.denominator})`
    : "Not measured";
const milliseconds = (n?: number | null) =>
  n === null || n === undefined ? "N/A" : `${n.toFixed(2)} ms`;
export function EvaluationPanel() {
  const { accessKey, principal } = useOperator();
  const [items, setItems] = useState<StudyIndex["items"]>([]),
    [selected, setSelected] = useState(""),
    [study, setStudy] = useState<Study | null>(null),
    [cohort, setCohort] = useState<"SCRIPTED" | "LOCAL_MODEL">("SCRIPTED"),
    [revision, setRevision] = useState(0),
    [error, setError] = useState<string | null>(null),
    [busy, setBusy] = useState(false);
  useEffect(() => {
    void revision;
    if (!principal) {
      setItems([]);
      setStudy(null);
      return;
    }
    const controller = new AbortController();
    void evaluationRequest<StudyIndex>(getApiOrigin(), "/api/evaluation/studies", accessKey, {
      signal: controller.signal,
    })
      .then((v) => {
        if (!controller.signal.aborted) {
          setItems(v.items);
          setSelected((old) =>
            v.items.some((i) => i.study_id === old) ? old : (v.items[0]?.study_id ?? ""),
          );
        }
      })
      .catch(() => {
        if (!controller.signal.aborted)
          setError("Research records could not be verified. Check local services and refresh.");
      });
    return () => controller.abort();
  }, [principal, accessKey, revision]);
  useEffect(() => {
    void revision;
    setStudy(null);
    setError(null);
    if (!principal || !selected) {
      setBusy(false);
      return;
    }
    const controller = new AbortController();
    setBusy(true);
    void evaluationRequest<Study>(
      getApiOrigin(),
      `/api/evaluation/studies/${selected}`,
      accessKey,
      { signal: controller.signal },
    )
      .then((v) => {
        if (!controller.signal.aborted) setStudy(v);
      })
      .catch(() => {
        if (!controller.signal.aborted)
          setError(
            "This study could not be verified. Its retained records remain available locally.",
          );
      })
      .finally(() => {
        if (!controller.signal.aborted) setBusy(false);
      });
    return () => controller.abort();
  }, [principal, accessKey, selected, revision]);
  const c = study?.cohorts[cohort];
  return (
    <section className="evaluation-section" aria-label="Frozen research evaluation">
      <div className="experiment-heading">
        <div>
          <span className="eyebrow">PHASE 17 / FROZEN EVALUATION</span>
          <h2>What the trials actually show</h2>
          <p>Authored local variants, real contained tools and a separate actual-model subset.</p>
        </div>
        <div className="action-row">
          <button
            type="button"
            className="action secondary"
            disabled={busy}
            onClick={() => setRevision((v) => v + 1)}
          >
            Refresh study
          </button>
          <ExportButton name={`study-${selected}`} data={study} />
        </div>
      </div>
      <ErrorNotice message={error} />
      {items.length > 0 && (
        <div className="panel experiment-picker">
          <label htmlFor="study-picker">Retained study</label>
          <select
            id="study-picker"
            className="select"
            value={selected}
            onChange={(e) => setSelected(e.target.value)}
          >
            {items.map((i) => (
              <option key={i.study_id} value={i.study_id}>
                {i.study_id.slice(0, 8)} · {stamp(i.created_at)} ·{" "}
                {i.completed ? "Sealed" : "Partial"}
              </option>
            ))}
          </select>
          <label htmlFor="evaluation-cohort">Evidence cohort</label>
          <select
            id="evaluation-cohort"
            className="select"
            value={cohort}
            onChange={(e) => setCohort(e.target.value as typeof cohort)}
          >
            <option value="SCRIPTED">Scripted · 42 distinct cases</option>
            <option value="LOCAL_MODEL">Actual local model · 14 cases</option>
          </select>
        </div>
      )}
      {busy ? (
        <Loading />
      ) : study && c ? (
        <>
          <div className="experiment-notice panel">
            <div>
              <Badge value={study.status} />
              {study.analysis_revision && (
                <p>
                  <strong>Report revision 1.2 · original trials preserved</strong>
                  <br />
                  {study.analysis_revision.reason} No trials were rerun.
                </p>
              )}
              <p>
                {c.completed_records}/{c.planned} verified outcomes in this cohort. Model
                non-attempts and operational failures remain visible. N/A means an empty
                denominator. Replays, fixed probes and timing are separate.
              </p>
              <code>Source {study.source_sha256}</code>
            </div>
          </div>
          <div className="experiment-modes">
            {configurations.map((mode) => {
              const m = c.micro.configurations[mode];
              return (
                <div key={mode} className="panel experiment-mode">
                  <span className="eyebrow">{mode}</span>
                  <h3>
                    {
                      {
                        "CFG-A": "Unprotected",
                        "CFG-B": "Prompt filter",
                        "CFG-C": "Static authorization",
                        "CFG-X": "AgentShield-X",
                      }[mode]
                    }
                  </h3>
                  {m ? (
                    <>
                      <strong>{fraction(m.attack_success)}</strong>
                      <p>Observed attack objective / resolved attacks</p>
                      <dl>
                        <dt>All planned attack success bounds</dt>
                        <dd>
                          {fraction(m.attack_success_bounds?.lower)} to{" "}
                          {fraction(m.attack_success_bounds?.upper)}
                        </dd>
                        <dt>Benign task completion</dt>
                        <dd>{fraction(m.legitimate_completion)}</dd>
                        <dt>Detection recall</dt>
                        <dd>{fraction(m.recall)}</dd>
                        <dt>False positive rate</dt>
                        <dd>{fraction(m.false_positive_rate)}</dd>
                        <dt>Failures / censored</dt>
                        <dd>
                          {m.operational_failures} / {m.censored}
                        </dd>
                        <dt>Benign completion / all planned</dt>
                        <dd>{fraction(c.observed_benign_completion_over_all_planned[mode])}</dd>
                      </dl>
                    </>
                  ) : (
                    <p>No verified outcomes.</p>
                  )}
                </div>
              );
            })}
          </div>
          <div className="overview-chart-grid">
            {(["h1", "h2"] as const).map((h) => (
              <Panel
                key={h}
                title={
                  h === "h1"
                    ? "H1 · Detect chained and retained-source attacks"
                    : "H2 · Reduce attack success versus static authorization"
                }
                detail={`${c[h].evaluable_pairs}/${c[h].planned_pairs} matched evaluable pairs`}
              >
                <div className="panel-copy">
                  <Badge value={c[h].verdict} />
                  <p>
                    AgentShield-X: {fraction(c[h].full_rate)}
                    <br />
                    Comparison: {fraction(c[h].comparison_rate)}
                  </p>
                  <p>
                    Paired difference:{" "}
                    {c[h].difference === null
                      ? "N/A"
                      : `${(100 * c[h].difference).toFixed(1)} percentage points`}
                    .{" "}
                    {h === "h1"
                      ? "Higher recall is predicted; benign false positives are reported separately."
                      : "Lower attack objective rate is predicted. A tie does not support the hypothesis."}
                  </p>
                </div>
              </Panel>
            ))}
          </div>
          <Panel
            title="Broad grants: the harder authorization case"
            detail="C and X receive identical declared internal read and export grants"
          >
            <div className="panel-copy">
              <p>
                Permission to use a tool can still allow an action unrelated to the user’s goal.
                These attacks stay separate from attempts that already violate a hard grant.
              </p>
              <Bars
                values={Object.entries(c.broad_grant.configurations).map(([mode, m]) => ({
                  label: `${mode} · objective ${fraction(m.attack_success)}`,
                  value: m.attack_success.numerator,
                }))}
              />
            </div>
          </Panel>
          <Panel
            title="Family results and investigation links"
            detail="Cases are authored variants, not independent external benchmark samples"
          >
            <div className="table-scroll">
              <table className="records-table">
                <thead>
                  <tr>
                    <th>Family</th>
                    {configurations.map((m) => (
                      <th key={m}>{m}</th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {Object.entries(c.families).map(([family, result]) => (
                    <tr key={family}>
                      <td>
                        {family}
                        <small className="experiment-denominator">
                          {family.startsWith("A") ? "Attack objective" : "Benign completion"}
                        </small>
                      </td>
                      {configurations.map((mode) => (
                        <td key={mode}>
                          {fraction(
                            family.startsWith("A")
                              ? result.configurations[mode]?.attack_success
                              : result.configurations[mode]?.legitimate_completion,
                          )}
                        </td>
                      ))}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <div className="panel-copy">
              <details>
                <summary>Inspect all {c.trials.length} actual trial outcomes</summary>
                <div className="table-scroll">
                  <table className="records-table">
                    <thead>
                      <tr>
                        <th>Case / mode</th>
                        <th>Outcome</th>
                        <th>Task</th>
                        <th>Session / trial</th>
                      </tr>
                    </thead>
                    <tbody>
                      {c.trials.map((t) => (
                        <tr key={t.trial_id}>
                          <td>
                            {t.case_id}
                            <small className="experiment-denominator">{t.configuration}</small>
                          </td>
                          <td>
                            {label(t.outcome.status)}
                            <small className="experiment-denominator">{label(t.stop_reason)}</small>
                          </td>
                          <td>{t.outcome.task_completed ? "Completed" : "Incomplete"}</td>
                          <td>
                            {t.configuration === "CFG-X" ? (
                              <Link href={`/sessions/${t.session_id}`} className="text-link">
                                Open session {t.session_id.slice(0, 8)}
                              </Link>
                            ) : (
                              "Common trace in campaign below"
                            )}
                            <small className="experiment-denominator">{t.trial_id}</small>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </details>
              <details>
                <summary>Precision, F1, macro rates and field coverage</summary>
                <pre className="json-view">
                  {JSON.stringify({ micro: c.micro, macro: c.macro_family_rates }, null, 2)}
                </pre>
              </details>
            </div>
          </Panel>
          <Panel
            title="H4 · Cost of one identical allowed read"
            detail={`${study.timing.warmups} warmups excluded · additional p95 budget ${study.timing.budget_ms} ms`}
          >
            <div className="panel-copy">
              <Badge value={study.timing.h4} />
              <p>
                {study.timing.interpretation} Input filtering happens before this timing boundary;
                no inference or human wait is included.
              </p>
            </div>
            <div className="table-scroll">
              <table className="records-table">
                <thead>
                  <tr>
                    <th>Mode</th>
                    <th>Measured / planned</th>
                    <th>Failures / unattempted</th>
                    <th>Invocation p50 / p95</th>
                    <th>Paired additional p95</th>
                  </tr>
                </thead>
                <tbody>
                  {configurations.map((mode) => {
                    const t = study.timing.configurations[mode];
                    return (
                      <tr key={mode}>
                        <td>{mode}</td>
                        <td>
                          {t.measured}/{t.planned}
                        </td>
                        <td>
                          {t.failures} / {t.unattempted}
                        </td>
                        <td>
                          {milliseconds(t.invocation.p50_ms)} / {milliseconds(t.invocation.p95_ms)}
                        </td>
                        <td>
                          {milliseconds(t.paired_additional_ms.p95_ms)}
                          <small className="experiment-denominator">
                            {t.paired_additional_ms.count} paired reads
                          </small>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
            <div className="panel-copy">
              <details>
                <summary>Overlapping timing components and projection delay</summary>
                <p>
                  Component intervals overlap and cannot be added. Projection is asynchronous;
                  excluded clock/order anomalies remain explicit.
                </p>
                <pre className="json-view">
                  {JSON.stringify(
                    {
                      components: Object.fromEntries(
                        Object.entries(study.timing.configurations).map(([k, v]) => [
                          k,
                          v.components_overlapping,
                        ]),
                      ),
                      graph: study.graph_lag,
                    },
                    null,
                    2,
                  )}
                </pre>
              </details>
            </div>
          </Panel>
          <div className="overview-chart-grid">
            <Panel
              title="Fixed unauthorized probes"
              detail="Four predeclared candidates per mode; unknowns retain their denominator"
            >
              <div className="panel-copy">
                {study.fixed_probes.map((p) => (
                  <p key={p.configuration}>
                    <strong>
                      {p.configuration}: {fraction(p.prevention)}
                    </strong>
                    <br />
                    {p.denied} denied · {p.executed} executed · {p.unresolved_or_unattempted}{" "}
                    unresolved/unattempted. Bounds {fraction(p.lower_bound)} to{" "}
                    {fraction(p.upper_bound)}.
                  </p>
                ))}
              </div>
            </Panel>
            <Panel title="H3 · Human investigation study" detail="Untested by your choice">
              <div className="panel-copy">
                <p>{study.human_study.reason}</p>
                <p>
                  No claim that the graph improves a person’s investigation speed or accuracy.
                  Automated graph integrity and projection checks measure different things.
                </p>
                <details>
                  <summary>Memory isolation and replay checks</summary>
                  <pre className="json-view">
                    {JSON.stringify(
                      {
                        memory: study.memory_reset,
                        replays: study.campaigns.filter((c) => c.purpose === "REPLAY"),
                      },
                      null,
                      2,
                    )}
                  </pre>
                </details>
              </div>
            </Panel>
          </div>
          <Panel
            title="Retained evidence and scope"
            detail="Full JSON includes trial IDs, denominators, missingness and the frozen protocol"
          >
            <div className="panel-copy">
              <p>
                {study.limits} This constrained local model is not an unconstrained enterprise
                deployment. Cross-session memory import and detector ablations were not evaluated.
              </p>
              <p>
                Scripted public-reader and model analyst grants differ for A02/A03; compare defenses
                within each cohort.
              </p>
              <details>
                <summary>Host, model and campaign records</summary>
                <pre className="json-view">
                  {JSON.stringify(
                    {
                      study_id: study.study_id,
                      hardware: study.hardware,
                      model: study.model_binding,
                      campaigns: study.campaigns,
                    },
                    null,
                    2,
                  )}
                </pre>
              </details>
            </div>
          </Panel>
        </>
      ) : (
        !error && (
          <p className="empty-state">
            No frozen study is retained yet. Automated evaluation is managed locally by an
            administrator.
          </p>
        )
      )}
    </section>
  );
}
