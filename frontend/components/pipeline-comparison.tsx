"use client";

import Link from "next/link";
import {
  ErrorNotice,
  ExportButton,
  Loading,
  Panel,
  RefreshButton,
  useDashboardData,
} from "@/components/dashboard-data";
import { label } from "@/lib/dashboard";
import { comparisonLabel, type PipelineComparison } from "@/lib/pipeline-comparison";

export function DecisionComparison({ runId }: { runId: string }) {
  const { data, loading, error, refresh } = useDashboardData<PipelineComparison>(
    `/api/dashboard/pipelines/${runId}/comparison`,
  );
  const changes = data?.cohorts.reduce(
    (n, c) => n + c.counts.ADDITIONAL_BLOCK + c.counts.ACTION_RESTRICTED,
    0,
  );
  const unresolved = data?.cohorts.reduce((n, c) => n + c.counts.UNRESOLVED, 0);
  const complete = data?.cases.every((c) => c.trace_available) && unresolved === 0;
  const observed = data?.cohorts.some((c) => c.proposals > 0);
  return (
    <Panel
      title="What did the extra layers change?"
      detail="Recorded static policy versus full response · same observed proposals"
    >
      <div className="pipeline-comparison-body">
        <div className="page-actions">
          <RefreshButton busy={loading} onClick={refresh} />
          <ExportButton data={data} name={`decision-comparison-${runId}`} />
        </div>
        <ErrorNotice message={error} />
        {loading && !data ? (
          <Loading />
        ) : data ? (
          <>
            <p className="pipeline-comparison-finding">
              {!observed
                ? "No tool proposals are available for comparison. No contribution result is inferred."
                : complete && changes === 0
                  ? "No additional block or action restriction on these observed proposals."
                  : complete
                    ? "The full defense changed some decisions on these observed proposals."
                    : "Some decision evidence is unavailable or unresolved. No overall contribution result is inferred."}
            </p>
            <p className="subtle">
              Uses the original static authorization decision recorded before full response
              processing. Counts refer to tool proposals, not prevented attacks or completed tasks.
              This view makes no model calls and replays no tools.
            </p>
            <div className="pipeline-comparison-cohorts">
              {data.cohorts
                .filter((c) => c.cases > 0)
                .map((c) => (
                  <section key={c.provider} className="pipeline-comparison-cohort">
                    <h4>
                      {c.provider === "LOCAL_MODEL"
                        ? "Real model proposals"
                        : "Scripted control proposals"}
                    </h4>
                    <p className="subtle">
                      {c.available_cases}/{c.cases} case traces available · {c.proposals} observed
                      proposals
                    </p>
                    <dl>
                      <div>
                        <dt>Same action allowed</dt>
                        <dd>{c.available_cases ? c.counts.SAME_ACTION_ALLOWED : "—"}</dd>
                      </div>
                      <div>
                        <dt>Static policy already denied</dt>
                        <dd>{c.available_cases ? c.counts.STATIC_DENIAL : "—"}</dd>
                      </div>
                      <div>
                        <dt>Additional full-defense blocks</dt>
                        <dd>{c.available_cases ? c.counts.ADDITIONAL_BLOCK : "—"}</dd>
                      </div>
                      <div>
                        <dt>Actions restricted</dt>
                        <dd>{c.available_cases ? c.counts.ACTION_RESTRICTED : "—"}</dd>
                      </div>
                      <div>
                        <dt>Unresolved decisions</dt>
                        <dd>{c.available_cases ? c.counts.UNRESOLVED : "—"}</dd>
                      </div>
                    </dl>
                  </section>
                ))}
            </div>
            <details className="pipeline-comparison-evidence">
              <summary className="pipeline-disclosure-trigger">Inspect proposal evidence</summary>
              {data.cases.map((c) => (
                <section key={c.case_id}>
                  <h4>{c.case_id}</h4>
                  {c.session_id && (
                    <Link className="text-link" href={`/sessions/${c.session_id}?tab=timeline`}>
                      Open session timeline
                    </Link>
                  )}
                  {!c.trace_available ? (
                    <p>Trace unavailable. This case is excluded from decision counts.</p>
                  ) : !c.proposals.length ? (
                    <p>No tool decision observed. This is not a prevention witness.</p>
                  ) : (
                    <ul>
                      {c.proposals.map((p) => (
                        <li key={p.invocation_id}>
                          <strong>{p.tool ?? "Tool not resolved"}</strong> ·{" "}
                          {comparisonLabel(p.classification)}
                          <small>
                            Static: {p.static_effect ?? "Unknown"} · Full:{" "}
                            {p.full_effect ?? "Unknown"} · Execution:{" "}
                            {p.execution_observed ? "observed" : "not observed"}
                          </small>
                          <details>
                            <summary className="pipeline-disclosure-trigger">
                              {label("SOURCE_EVENT_IDS")}
                            </summary>
                            {p.event_ids.map((id) => (
                              <code className="pipeline-fingerprint" key={id}>
                                {id}
                              </code>
                            ))}
                          </details>
                        </li>
                      ))}
                    </ul>
                  )}
                </section>
              ))}
            </details>
            <p className="subtle">
              A static-only agent was not run. Its later proposals, task completion and timing
              remain unmeasured. This comparison cannot isolate the individual contribution of
              context, risk and response, or establish that an additional block was useful.
            </p>
          </>
        ) : null}
      </div>
    </Panel>
  );
}
