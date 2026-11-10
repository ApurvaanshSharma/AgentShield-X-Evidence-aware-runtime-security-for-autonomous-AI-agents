import type { MemoryView, SessionRiskState } from "@/lib/agent";

export function BehaviorState({
  state,
  memories,
  status,
}: {
  state: SessionRiskState | null;
  memories: MemoryView[];
  status: string;
}) {
  return (
    <section
      className="mt-5 rounded-md border border-primary/20 bg-primary/5 p-4"
      aria-label="Session behavior state"
    >
      <h4 className="text-sm font-medium">Session risk</h4>
      {state ? (
        <>
          <dl className="mt-3 grid grid-cols-2 gap-4 text-xs">
            <div>
              <dt className="text-muted-foreground">Current window</dt>
              <dd className="mt-1 font-mono text-primary">
                {state.current_score} / 100 · {state.current_level}
              </dd>
            </div>
            <div>
              <dt className="text-muted-foreground">Lifetime peak</dt>
              <dd className="mt-1 font-mono">
                {state.lifetime_peak} / 100 · {state.peak_level}
              </dd>
            </div>
          </dl>
          <p className="mt-3 text-[11px] leading-5 text-muted-foreground">
            Maximum across {state.window_count} assessed actions, within a {state.window_actions}
            -action window.{" "}
            {state.restriction_status === "CONTROL_STATE_STORED_SEPARATELY"
              ? "OPA response policy controls execution; persistent capabilities are shown separately."
              : "Historical advisory score; dynamic controls were not active in this run."}
          </p>
        </>
      ) : (
        <p className="mt-2 text-xs text-muted-foreground">
          {status === "LEGACY_NOT_EVALUATED"
            ? "Historical run: session correlation was not evaluated."
            : "No assessed action yet."}
        </p>
      )}
      <details className="mt-3 border-t border-border pt-3 text-xs">
        <summary className="cursor-pointer">
          Working memory · {memories.length} source-bound observations
        </summary>
        <p className="mt-2 text-[10px] leading-5 text-muted-foreground">
          Rebuilt from recorded observations for each fresh provider process. Labels describe data
          and never grant permission. Memory is isolated to this session.
        </p>
        <ul className="mt-2 max-h-48 space-y-2 overflow-y-auto">
          {memories.map((item) => (
            <li key={item.id} className="break-all text-[10px] leading-5">
              {item.tool.replaceAll("_", " ")} ·{" "}
              {item.resources
                .map((resource) => `${resource.sensitivity} / ${resource.origin}`)
                .join(", ")}
              <span className="block font-mono text-muted-foreground">
                Memory {item.id} · Event {item.source_event_id}
              </span>
            </li>
          ))}
        </ul>
      </details>
    </section>
  );
}
