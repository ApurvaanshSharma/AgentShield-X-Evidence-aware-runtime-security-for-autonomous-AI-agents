import type { RiskAssessment } from "@/lib/agent";

export function RiskContributions({ assessments }: { assessments: RiskAssessment[] }) {
  return (
    <section className="mt-5 border-t border-border pt-5" aria-label="Action risk contributions">
      <h4 className="text-sm font-medium">Action risk · RISK-v0.1</h4>
      <p className="mt-2 text-xs leading-5 text-muted-foreground">
        Project-defined score, not a probability of attack. The stored report identifies whether
        response controls were active. OPA authorization remains required. Current runs evaluate
        ordered rules. Historical Phase 10 runs retain their provisional range. A sequence match
        records observed behavior and does not prove malicious intent.
      </p>
      {assessments.length === 0 ? (
        <p className="mt-3 text-xs text-muted-foreground">
          No action assessment recorded for this run.
        </p>
      ) : (
        <div className="mt-4 space-y-3">
          {assessments.map(({ id, report }) => (
            <details key={id} className="rounded-md border border-border bg-background/40 p-3">
              <summary className="cursor-pointer text-xs leading-6">
                {report.action_sequence}. {report.facts.tool.replaceAll("_", " ")}
                <span className="ml-2 font-mono text-primary">
                  {report.score === null ? `Provisional ${report.provisional_score}` : report.score}
                  {" / 100 · "}
                  {report.provisional_level}
                </span>
                <span className="block pl-4 text-muted-foreground">
                  {report.score === null
                    ? `Range ${report.score_lower}–${report.score_upper} · up to ${report.upper_level}`
                    : report.correlation
                      ? `Sequence: ${report.correlation.matches.length ? "matched" : "no match"} · correlation-v1`
                      : "Complete assessment"}
                </span>
              </summary>
              {report.correlation?.matches.map((match) => (
                <p
                  key={match.pattern_id}
                  className="mt-3 break-all rounded border border-amber-400/30 p-2 text-[10px] leading-5"
                >
                  {match.pattern_id} · observed sequence, not proof of intent.
                  <br />
                  Supporting events: {match.supporting_event_ids.join(", ")}
                </p>
              ))}
              <dl className="mt-3 grid grid-cols-2 gap-2 border-t border-border pt-3 text-[11px]">
                {Object.entries(report.contributions).map(([name, component]) => (
                  <div key={name} className="rounded bg-card p-2">
                    <dt className="capitalize text-muted-foreground">
                      {name} · weight {component.weight}
                    </dt>
                    <dd className="mt-1 font-mono">
                      {component.display_points === "NOT_EVALUATED"
                        ? "Not evaluated"
                        : `${component.display_points} points`}
                    </dd>
                    <dd className="mt-1 text-[10px] text-muted-foreground">
                      {component.reason.replaceAll("_", " ").toLowerCase()}
                    </dd>
                  </div>
                ))}
              </dl>
              <p className="mt-3 text-[10px] leading-5 text-muted-foreground">
                Observed input origins: {report.facts.source_origins.join(", ")}. These record
                available inputs, not proof of causal influence.
              </p>
              <p className="mt-2 break-all font-mono text-[10px] text-muted-foreground">
                Assessment {id} · Invocation {report.facts.invocation_id}
              </p>
            </details>
          ))}
        </div>
      )}
    </section>
  );
}
