"use client";
import {
  ArrowUpRight,
  ChevronLeft,
  ChevronRight,
  Copy,
  Download,
  RefreshCw,
  Search,
} from "lucide-react";
import Link from "next/link";
import { useEffect, useState } from "react";
import { useOperator } from "@/components/operator-context";
import {
  dashboardRequest,
  downloadJson,
  label,
  type Row,
  type Series,
  stamp,
  type Timeline,
} from "@/lib/dashboard";
import { getApiOrigin } from "@/lib/health";

export function useDashboardData<T>(path: string, polling = false) {
  const { accessKey, principal } = useOperator();
  const [data, setData] = useState<T | null>(null),
    [loading, setLoading] = useState(false),
    [error, setError] = useState<string | null>(null),
    [revision, setRevision] = useState(0);
  useEffect(() => {
    void revision;
    setData(null);
    if (!principal) {
      setLoading(false);
      setError(null);
      return;
    }
    let mounted = true,
      active = false;
    const controller = new AbortController();
    const load = async () => {
      if (active) return;
      active = true;
      setLoading(true);
      try {
        const result = await dashboardRequest<T>(getApiOrigin(), path, accessKey, {
          signal: controller.signal,
        });
        if (mounted) {
          setData(result);
          setError(null);
        }
      } catch {
        if (mounted && !controller.signal.aborted)
          setError(
            "Data could not be verified. Check system health, then refresh. Existing values are the last successful read.",
          );
      } finally {
        active = false;
        if (mounted) setLoading(false);
      }
    };
    void load();
    const timer = polling ? setInterval(() => void load(), 10000) : null;
    return () => {
      mounted = false;
      controller.abort();
      if (timer) clearInterval(timer);
    };
  }, [path, accessKey, principal, revision, polling]);
  return { data, loading, error, refresh: () => setRevision((v) => v + 1) };
}
export function Gate({ children }: { children: React.ReactNode }) {
  const { principal } = useOperator();
  return (
    <>
      {!principal && (
        <div className="sign-in-state panel">
          <span className="eyebrow">YOUR SECURITY WORKSPACE</span>
          <h2>Follow every action back to its evidence.</h2>
          <p>
            Sign in using the operator access button above to view stored sessions, security
            decisions and actual runtime activity.
          </p>
          <div className="sign-in-features">
            <span>Authenticated access</span>
            <span>Actual stored evidence</span>
            <span>Local environment</span>
          </div>
        </div>
      )}
      <div hidden={!principal}>{children}</div>
    </>
  );
}
export function Badge({ value }: { value: unknown }) {
  const text = String(value ?? "UNSCORED"),
    tone = /BLOCK|REJECT|FAILED|FAILURE|DENIED|CRITICAL|UNAVAILABLE|OBJECTIVE_OBSERVED/i.test(text)
      ? "danger"
      : /PENDING|APPROVAL|HIGH|UNKNOWN|RESTRICT|WAITING|DEGRADED|CATCHING_UP/i.test(text)
        ? "warning"
        : /COMPLETED|ALLOW|SUCCEEDED|REGISTERED|ready|LOW|MONITOR/i.test(text)
          ? "success"
          : "neutral";
  return (
    <span className={`badge ${tone}`}>
      <span />
      {label(text)}
    </span>
  );
}
export const modeLabel = (v: unknown) =>
  ({
    PIPELINE_SCRIPTED: "Pipeline · scripted control",
    PIPELINE_LOCAL_MODEL: "Pipeline · real model",
    LOCAL_MODEL_PILOT: "Real model",
    LOCAL_MODEL_EVALUATION: "Real model evaluation",
    SCRIPTED_EVALUATION: "Scripted evaluation",
    FIXED_OPERATION: "Fixed timing operation",
    SCRIPTED_SCENARIO: "Scripted scenario",
    NORMAL_WORKFLOW: "Workflow",
    LEGACY: "Historical",
  })[String(v) as "LOCAL_MODEL_PILOT"] ?? label(v);
export function PageTitle({
  title,
  description,
  eyebrow = "SECURITY WORKSPACE",
  children,
}: {
  title: string;
  description: string;
  eyebrow?: string;
  children?: React.ReactNode;
}) {
  return (
    <div className="page-heading">
      <div>
        <p className="eyebrow">{eyebrow}</p>
        <h1>{title}</h1>
        <p className="page-description">{description}</p>
      </div>
      <div className="page-actions">{children}</div>
    </div>
  );
}
export function RefreshButton({ onClick, busy }: { onClick: () => void; busy?: boolean }) {
  return (
    <button type="button" className="action secondary" disabled={busy} onClick={onClick}>
      <RefreshCw size={14} className={busy ? "spin" : ""} />
      Refresh
    </button>
  );
}
export function ExportButton({ data, name }: { data: unknown; name: string }) {
  return (
    <button
      type="button"
      className="action secondary"
      disabled={!data}
      onClick={() => downloadJson(name, data)}
    >
      <Download size={14} />
      Export JSON
    </button>
  );
}
export function ErrorNotice({ message }: { message: string | null }) {
  return message ? (
    <div role="alert" className="error-notice">
      {message}
    </div>
  ) : null;
}
export function Empty({
  title = "No records in this view",
  description = "Try a different time window or clear the filters.",
  children,
}: {
  title?: string;
  description?: string;
  children?: React.ReactNode;
}) {
  return (
    <div className="empty-state">
      <Search size={26} />
      <h3>{title}</h3>
      <p>{description}</p>
      {children}
    </div>
  );
}
export function Loading() {
  return (
    <div className="loading-state" role="status" aria-busy="true">
      <RefreshCw size={18} className="spin" />
      <span>Loading actual records…</span>
    </div>
  );
}
export function Panel({
  title,
  detail,
  children,
  action,
}: {
  title: string;
  detail?: string;
  children: React.ReactNode;
  action?: React.ReactNode;
}) {
  return (
    <section className="panel">
      <div className="panel-heading">
        <div>
          <h2>{title}</h2>
          {detail && <p>{detail}</p>}
        </div>
        {action}
      </div>
      {children}
    </section>
  );
}
export function Bars({ values, unit = "records" }: { values: Series; unit?: string }) {
  const max = Math.max(1, ...values.map((v) => v.value));
  return values.length ? (
    <div className="bars">
      {values.map((v) => (
        <div key={v.label} className="bar-row">
          <div>
            <span>{label(v.label)}</span>
            <strong className="mono">{v.value.toLocaleString()}</strong>
          </div>
          <div className="bar-track">
            <span style={{ width: `${(v.value / max) * 100}%` }} title={`${v.value} ${unit}`} />
          </div>
        </div>
      ))}
    </div>
  ) : (
    <Empty
      title="No matching records"
      description="Counts appear after relevant activity is recorded."
    />
  );
}
export function Trend({ values, risk = false }: { values: Timeline; risk?: boolean }) {
  if (!values.length)
    return (
      <Empty
        title="No measurements in this window"
        description="This chart only uses actual recorded values."
      />
    );
  const max = risk ? 100 : Math.max(1, ...values.map((v) => v.value));
  const width = 700,
    height = 160,
    gap = 4,
    bar = (width - gap * values.length) / values.length;
  return (
    <div className="trend">
      <div className="chart-y">
        <span>{max.toLocaleString()}</span>
        <span>{Math.round(max / 2)}</span>
        <span>0</span>
      </div>
      <svg
        viewBox={`0 0 ${width} ${height + 26}`}
        role="img"
        aria-label={
          risk ? "Maximum stored action risk by time bucket" : "Actual event count by time bucket"
        }
      >
        {[0, 0.5, 1].map((v) => (
          <line
            key={v}
            x1="0"
            y1={v * height}
            x2={width}
            y2={v * height}
            stroke="var(--border)"
            strokeDasharray="3 5"
          />
        ))}
        {values.map((v, i) => (
          <rect
            key={v.at}
            x={i * (bar + gap) + 2}
            y={height - Math.max(2, (v.value / max) * height)}
            width={Math.max(1, bar)}
            height={Math.max(2, (v.value / max) * height)}
            rx={Math.min(3, bar / 4)}
            fill={risk && v.value >= 50 ? "#e3ae68" : "#65cbb0"}
            opacity={0.85}
          >
            <title>
              {stamp(v.at)} · {v.value}
              {risk ? " / 100" : " events"}
            </title>
          </rect>
        ))}
        <text x="0" y={height + 23} fill="#8e9caf" fontSize="12">
          {stamp(values[0].at)}
        </text>
        <text x={width} y={height + 23} textAnchor="end" fill="#8e9caf" fontSize="12">
          {stamp(values.at(-1)?.at)}
        </text>
      </svg>
    </div>
  );
}
type Column = { key: string; name: string };
export function RecordsTable({
  rows,
  columns,
  kind,
}: {
  rows: Row[];
  columns: Column[];
  kind: string;
}) {
  const href = (r: Row) =>
    kind === "sessions"
      ? `/sessions/${r.id}`
      : kind === "agents"
        ? `/sessions?agent=${r.id}`
        : kind === "incidents"
          ? `/evidence?session=${r.session_id}&incident=${r.id}`
          : `/sessions/${r.session_id}?tab=${kind === "events" ? "timeline" : "decisions"}`;
  return rows.length ? (
    <div className="table-scroll">
      <table className="records-table">
        <thead>
          <tr>
            {columns.map((c) => (
              <th key={c.key} scope="col">
                {c.name}
              </th>
            ))}
            <th scope="col">
              <span className="sr-only">Inspect record</span>
            </th>
          </tr>
        </thead>
        <tbody>
          {rows.map((r) => (
            <tr key={r.id}>
              {columns.map((c, i) => {
                const value = r[c.key];
                return (
                  <td key={c.key}>
                    {i === 0 ? (
                      <Link href={href(r)} className="record-link">
                        <span>
                          {c.key === "id"
                            ? String(value).slice(0, 8)
                            : String(value ?? "Not recorded")}
                        </span>
                        {c.key === "goal" && (
                          <small className="mono">
                            {r.id.slice(0, 8)} · {modeLabel(r.cohort)}
                          </small>
                        )}
                      </Link>
                    ) : ["status", "effect", "level"].includes(c.key) ? (
                      <Badge value={value} />
                    ) : c.key === "cohort" ? (
                      <span className="mode-label">{modeLabel(value)}</span>
                    ) : c.key === "risk_score" ? (
                      <span className={`risk-value ${Number(value) >= 50 ? "elevated" : ""}`}>
                        {value === null ? "Unscored" : String(value)}
                        {value !== null && <small>/100</small>}
                      </span>
                    ) : c.key.endsWith("_at") ? (
                      <span className="timestamp">{stamp(value)}</span>
                    ) : c.key === "session_id" ? (
                      <Link className="mono subtle" href={`/sessions/${String(value)}`}>
                        {String(value).slice(0, 8)}
                      </Link>
                    ) : c.key === "tool" ||
                      c.key === "event_type" ||
                      c.key === "reason" ||
                      c.key === "outcome" ? (
                      <span className="cell-text" title={String(value ?? "")}>
                        {label(value)}
                      </span>
                    ) : (
                      <span className="cell-text">{String(value ?? "Not recorded")}</span>
                    )}
                  </td>
                );
              })}
              <td>
                <Link href={href(r)} className="inspect-link" aria-label={`Inspect ${r.id}`}>
                  <ArrowUpRight size={15} />
                </Link>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  ) : (
    <Empty />
  );
}
export function Pager({
  total,
  offset,
  count,
  onPage,
}: {
  total: number;
  offset: number;
  count: number;
  onPage: (v: number) => void;
}) {
  return (
    <div className="pager">
      <span>
        {count ? `${offset + 1}–${offset + count}` : "0"} of {total.toLocaleString()} records
      </span>
      <div>
        <button
          type="button"
          className="icon-button"
          aria-label="Previous page"
          disabled={offset === 0}
          onClick={() => onPage(Math.max(0, offset - 20))}
        >
          <ChevronLeft size={16} />
        </button>
        <button
          type="button"
          className="icon-button"
          aria-label="Next page"
          disabled={offset + count >= total}
          onClick={() => onPage(offset + 20)}
        >
          <ChevronRight size={16} />
        </button>
      </div>
    </div>
  );
}
export function CopyId({ value }: { value: string }) {
  const [copied, setCopied] = useState(false);
  const [failed, setFailed] = useState(false);
  return (
    <button
      type="button"
      className="action secondary"
      onClick={() => {
        void navigator.clipboard
          .writeText(value)
          .then(() => {
            setCopied(true);
            setFailed(false);
          })
          .catch(() => setFailed(true));
      }}
    >
      <Copy size={14} />
      {copied ? "Copied" : failed ? "Copy unavailable" : "Copy ID"}
    </button>
  );
}
