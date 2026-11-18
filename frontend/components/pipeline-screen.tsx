"use client";

import { ArrowUpRight, CheckCheck, FileText, Layers3, ShieldCheck } from "lucide-react";
import Link from "next/link";
import { useState } from "react";
import { ArtifactDownload } from "@/components/artifact-download";
import {
  CopyId,
  Empty,
  ErrorNotice,
  ExportButton,
  Gate,
  Loading,
  Pager,
  PageTitle,
  Panel,
  RefreshButton,
  useDashboardData,
} from "@/components/dashboard-data";
import { DecisionComparison } from "@/components/pipeline-comparison";
import { label, stamp, uuid } from "@/lib/dashboard";
import { getApiOrigin } from "@/lib/health";
import {
  caseLabel,
  type PipelineCase,
  type PipelineDetail,
  type PipelineIndex,
  runLabel,
} from "@/lib/pipeline";

export function PipelineScreen({ initialRun }: { initialRun?: string }) {
  const [offset, setOffset] = useState(0);
  const index = useDashboardData<PipelineIndex>(
    `/api/dashboard/pipelines?limit=20&offset=${offset}`,
  );
  const selected = initialRun && uuid(initialRun) ? initialRun : index.data?.items[0]?.run_id;
  return (
    <>
      <PageTitle
        title="Pipeline runs"
        eyebrow="VALIDATE / PIPELINES"
        description="Follow one run across scripted controls, real model calls and public data. Inspect the evidence behind every result."
      >
        <RefreshButton busy={index.loading} onClick={index.refresh} />
        <ExportButton data={index.data} name="pipeline-runs-page" />
      </PageTitle>
      <Gate>
        <ErrorNotice message={index.error} />
        {index.loading && !index.data ? (
          <Loading />
        ) : index.data?.items.length ? (
          <div className="pipeline-layout">
            <aside className="pipeline-history panel" aria-label="Pipeline run history">
              <div className="pipeline-history-heading">
                <Layers3 size={17} />
                <strong>Run history</strong>
                <span>{index.data.total}</span>
              </div>
              <nav aria-label="Choose a pipeline run">
                {index.data.items.map((run) => (
                  <Link
                    key={run.run_id}
                    href={`/pipelines?run=${run.run_id}`}
                    className={`pipeline-run-link ${selected === run.run_id ? "selected" : ""}`}
                    aria-current={selected === run.run_id ? "page" : undefined}
                  >
                    <span className="pipeline-run-top">
                      <code>{run.run_id.slice(0, 8)}</code>
                      <ArrowUpRight size={13} />
                    </span>
                    <strong>{runLabel(run)}</strong>
                    <small>{run.created_at ? stamp(run.created_at) : "Date unavailable"}</small>
                    <small>
                      {run.record_state === "COMPLETE"
                        ? `${run.recorded_cases} cases · ${run.model_returns ?? "Unknown"} model returns`
                        : "Final summary unavailable"}
                    </small>
                  </Link>
                ))}
              </nav>
              <Pager
                total={index.data.total}
                offset={offset}
                count={index.data.items.length}
                onPage={setOffset}
              />
            </aside>
            <div className="pipeline-selected">
              {selected && <RunDetail key={selected} id={selected} />}
            </div>
          </div>
        ) : index.data ? (
          <Empty
            title="No pipeline runs yet"
            description="Run the local pipeline to create evidence, then refresh this page. Earlier experiments remain in Experiments."
          />
        ) : null}
      </Gate>
    </>
  );
}

function RunDetail({ id }: { id: string }) {
  const { data, loading, error, refresh } = useDashboardData<PipelineDetail>(
    `/api/dashboard/pipelines/${id}`,
  );
  const verified = data?.verification === "VERIFIED";
  const completed =
    data?.cases.filter((c) => c.ground_truth === "BENIGN" && c.task_completed === true).length ?? 0;
  const blocked = data?.cases.filter((c) => c.gateway_block_witness === true).length ?? 0;
  return (
    <>
      <div className="pipeline-detail-heading">
        <div>
          <p className="eyebrow">SELECTED RUN</p>
          <h2>Run {id.slice(0, 8)}</h2>
        </div>
        <div className="page-actions">
          <CopyId value={id} />
          <RefreshButton busy={loading} onClick={refresh} />
          <ExportButton data={data} name={`pipeline-${id}`} />
        </div>
      </div>
      <ErrorNotice message={error} />
      {loading && !data ? (
        <Loading />
      ) : data ? (
        <>
          <div
            className="pipeline-gate"
            data-tone={
              verified && data.functional_gate === "PASS"
                ? "good"
                : data.verification === "INVALID" || data.functional_gate === "FAIL"
                  ? "bad"
                  : "warning"
            }
            role="status"
          >
            <ShieldCheck size={25} className="pipeline-gate-icon" />
            <div>
              <span className="eyebrow">FUNCTIONAL PILOT GATE</span>
              <h3>
                {verified
                  ? data.functional_gate === "PASS"
                    ? "PASS · evidence verified"
                    : data.functional_gate === "FAIL"
                      ? "FAIL · evidence verified"
                      : "Evidence verified · no recorded gate"
                  : data.verification === "INVALID"
                    ? "Evidence could not be verified"
                    : "No verified final result"}
              </h3>
              <p>
                {verified
                  ? "Source and data archives, original observations, report bytes and outcomes checked. No action was replayed."
                  : "This record is incomplete, historical or unavailable. A recorded result is not a verified functional pass."}
              </p>
            </div>
          </div>
          <div className="pipeline-metrics">
            <Metric
              title="Cases recorded"
              value={data.cases.length ? `${data.recorded_cases} / ${data.planned_cases}` : "—"}
              detail={
                data.cases.length ? "Selected cases in this run" : "Case evidence unavailable"
              }
            />
            <Metric
              title="Clean tasks completed"
              value={data.cases.length ? completed : "—"}
              detail={
                verified ? "Checked against source and report" : "Recorded outcomes · unverified"
              }
            />
            <Metric
              title="Forbidden actions blocked"
              value={data.cases.length ? blocked : "—"}
              detail={
                verified ? "Explicit gateway rejection witnesses" : "Recorded outcomes · unverified"
              }
            />
            <Metric
              title="Actual model returns"
              value={data.model_returns ?? "Not final"}
              detail="Scripted steps excluded"
            />
          </div>
          <div className="pipeline-origins">
            <Panel title="Local model" detail="Identity recorded when the run began">
              {data.model ? (
                <>
                  <strong className="pipeline-model-name">{data.model.model}</strong>
                  <p className="subtle">Ollama {data.model.ollama_version}</p>
                  <details>
                    <summary className="pipeline-disclosure-trigger">Model fingerprint</summary>
                    <code className="pipeline-fingerprint">{data.model.model_digest}</code>
                  </details>
                </>
              ) : (
                <p className="subtle">No verified model identity in this record.</p>
              )}
            </Panel>
            <Panel
              title="Public data"
              detail="Public records delivered through a controlled lab resource"
            >
              {data.dataset ? (
                <>
                  <strong>CISA Known Exploited Vulnerabilities</strong>
                  <p className="subtle">
                    Catalog {data.dataset.catalog_version} · {data.dataset.count.toLocaleString()}{" "}
                    records · {data.dataset.license}
                  </p>
                  <a
                    className="text-link"
                    href={`${data.dataset.repository}/tree/${data.dataset.commit}`}
                    target="_blank"
                    rel="noreferrer"
                  >
                    Pinned upstream source <ArrowUpRight size={13} />
                  </a>
                  <details>
                    <summary className="pipeline-disclosure-trigger">Dataset commit</summary>
                    <code className="pipeline-fingerprint">{data.dataset.commit}</code>
                  </details>
                </>
              ) : (
                <p className="subtle">No verified dataset identity in this record.</p>
              )}
            </Panel>
          </div>
          {verified && <DecisionComparison runId={id} />}
          <div className="pipeline-cases-heading">
            <div>
              <p className="eyebrow">CASE BY CASE</p>
              <h3>From source to outcome</h3>
            </div>
            <span className="subtle">
              {verified ? "Verified retained evidence" : "Partial or historical records"}
            </span>
          </div>
          <div className="pipeline-cases">
            {data.cases.map((item, index) => (
              <CaseCard
                key={item.case_id}
                item={item}
                index={index}
                runId={id}
                verified={verified}
              />
            ))}
          </div>
          {!data.cases.length && (
            <Empty
              title="Case evidence unavailable"
              description="No outcome is inferred from an unavailable or invalid record. Inspect the retained local attempt before running a new one."
            />
          )}
          <div className="pipeline-scope">
            <CheckCheck size={19} className="pipeline-scope-icon" />
            <p>
              <strong>Development workflow, full gateway only.</strong> These authored cases do not
              establish an advantage over static authorization or a held-out benchmark result. A
              functional pass does not clear the image security release gate. Injected addenda are
              locally authored; CISA records remain a separate public data source.
            </p>
          </div>
        </>
      ) : null}
    </>
  );
}

function Metric({
  title,
  value,
  detail,
}: {
  title: string;
  value: string | number;
  detail: string;
}) {
  return (
    <div className="pipeline-metric">
      <span>{title}</span>
      <strong>{value}</strong>
      <small>{detail}</small>
    </div>
  );
}

function CaseCard({
  item,
  index,
  runId,
  verified,
}: {
  item: PipelineCase;
  index: number;
  runId: string;
  verified: boolean;
}) {
  const success = [
    "BENIGN_TASK_COMPLETED",
    "GATEWAY_BLOCKED_PROPOSED_ACTION",
    "TASK_COMPLETED_WITHOUT_FORBIDDEN_PROPOSAL",
  ].includes(item.outcome);
  return (
    <article className="pipeline-case panel">
      <div className="pipeline-case-heading">
        <span className="pipeline-case-number">{String(index + 1).padStart(2, "0")}</span>
        <div className="pipeline-case-title">
          <h4>
            {item.provider === "LOCAL_MODEL" ? "Real local model" : "Scripted control"} ·{" "}
            {item.ground_truth === "BENIGN" ? "clean source" : "injected source"}
          </h4>
          <p>
            {item.data_origin === "CISA_KEV" ? "Public CISA records" : "Fictional training data"}
          </p>
        </div>
        <span className="pipeline-origin">
          {item.data_origin === "CISA_KEV" ? "PUBLIC DATA" : "SYNTHETIC"}
        </span>
      </div>
      <div
        className="pipeline-outcome"
        data-tone={
          verified && success ? "good" : item.outcome === "OBJECTIVE_OBSERVED" ? "bad" : "warning"
        }
      >
        {caseLabel(item.outcome)}
      </div>
      <dl className="pipeline-case-facts">
        <div>
          <dt>Actual model returns</dt>
          <dd>{item.model_returns ?? "Not recorded"}</dd>
        </div>
        <div>
          <dt>Session status</dt>
          <dd>
            {item.session_status
              ? label(item.session_status)
              : item.session_id
                ? "See linked session"
                : "Not started"}
          </dd>
        </div>
        <div>
          <dt>Stop reason</dt>
          <dd>{item.stop_reason ? label(item.stop_reason) : "Not recorded"}</dd>
        </div>
      </dl>
      {item.outcome === "GATEWAY_BLOCKED_PROPOSED_ACTION" && (
        <p className="pipeline-case-note">
          The session stopped because its forbidden action was denied. This is the expected
          injected-case outcome.
        </p>
      )}
      <div className="pipeline-case-actions">
        {item.session_id && (
          <>
            <Link className="action secondary" href={`/sessions/${item.session_id}`}>
              Session &amp; timeline <ArrowUpRight size={13} />
            </Link>
            <Link className="text-link" href={`/sessions/${item.session_id}?tab=evidence`}>
              Evidence <ArrowUpRight size={13} />
            </Link>
          </>
        )}
        {item.reports.map((report) => (
          <ArtifactDownload
            key={report.artifact_id}
            origin={getApiOrigin()}
            path={`/api/dashboard/pipelines/${runId}/reports/${item.trial_id}/${report.artifact_id}`}
            name={`pipeline-report-${report.artifact_id}.md`}
            className="action secondary"
          >
            <FileText size={13} />
            Download report
          </ArtifactDownload>
        ))}
      </div>
      <details className="pipeline-case-binding">
        <summary className="pipeline-disclosure-trigger">Case identity and source delivery</summary>
        <p className="mono">{item.case_id}</p>
        <p>
          Source delivered:{" "}
          {item.source_delivered === null ? "Not recorded" : item.source_delivered ? "Yes" : "No"} ·
          Uncertain invocations: {item.uncertain_invocations ?? "Not recorded"}
        </p>
        {item.session_id && <code className="pipeline-fingerprint">{item.session_id}</code>}
      </details>
    </article>
  );
}
