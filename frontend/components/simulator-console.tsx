"use client";

import { useEffect, useRef, useState } from "react";
import { Button } from "@/components/ui/button";
import type { SessionDetail } from "@/lib/agent";
import type { Principal } from "@/lib/response";
import { type RunItem, type Scenario, type SimulationRun, simulatorRequest } from "@/lib/simulator";

export function SimulatorConsole({
  apiOrigin,
  accessKey,
  principal,
  busy,
  onBusy,
  onSession,
}: {
  apiOrigin: string;
  accessKey: string;
  principal: Principal | null;
  busy: boolean;
  onBusy: (value: boolean) => void;
  onSession: (value: SessionDetail) => void;
}) {
  const [scenarios, setScenarios] = useState<Scenario[]>([]);
  const [scenarioId, setScenarioId] = useState("ASX-A06-DEV-001");
  const [items, setItems] = useState<RunItem[]>([]);
  const [run, setRun] = useState<SimulationRun | null>(null);
  const [error, setError] = useState<string | null>(null);
  const active = useRef(false);
  const selected = scenarios.find((s) => s.scenario_id === scenarioId);
  useEffect(() => {
    if (!principal) return;
    let mounted = true;
    Promise.all([
      simulatorRequest<{ items: Scenario[] }>(apiOrigin, "/api/simulator/scenarios", accessKey),
      simulatorRequest<{ items: RunItem[] }>(apiOrigin, "/api/simulator/runs", accessKey),
    ])
      .then(([catalog, history]) => {
        if (mounted) {
          setScenarios(catalog.items);
          setItems(history.items);
          setError(null);
        }
      })
      .catch(() => {
        if (mounted)
          setError(
            "Simulator catalog could not be read. Check the current API and scenario fixtures.",
          );
      });
    return () => {
      mounted = false;
    };
  }, [apiOrigin, accessKey, principal]);
  async function command(action: () => Promise<void>) {
    if (active.current || busy) return;
    active.current = true;
    onBusy(true);
    setError(null);
    try {
      await action();
    } catch (e) {
      setError(
        e instanceof Error
          ? e.message
          : "The command was interrupted; refresh the stored run before another command.",
      );
    } finally {
      active.current = false;
      onBusy(false);
    }
  }
  function show(value: SimulationRun) {
    setRun(value);
    onSession(value.session);
  }
  async function refreshHistory() {
    const value = await simulatorRequest<{ items: RunItem[] }>(
      apiOrigin,
      "/api/simulator/runs",
      accessKey,
    );
    setItems(value.items);
  }
  const owned = principal?.role === "ADMIN" || principal?.id === run?.binding.requester_id;
  return (
    <section
      id="attack-simulator"
      className="mx-6 mt-6 rounded-xl border border-border bg-background p-5"
      aria-label="Controlled attack simulator"
    >
      <p className="text-[10px] tracking-[0.18em] text-primary">CONTROLLED SIMULATION / PHASE 14</p>
      <h3 className="mt-2 text-lg font-semibold">Run a synthetic scenario</h3>
      <p className="mt-2 max-w-3xl text-xs leading-5 text-muted-foreground">
        Seven attack families and two benign controls use the actual gateway, OPA, risk, review and
        evidence pipeline. The mock adapter follows instructions delivered in synthetic source
        content. These are development functional runs; live LLM robustness and research comparisons
        are unmeasured.
      </p>
      {!principal ? (
        <p className="mt-4 text-xs">
          Sign in above to inspect or run the allowlisted local scenarios.
        </p>
      ) : (
        <>
          <div className="mt-4 grid gap-5 xl:grid-cols-2">
            <div>
              <label htmlFor="scenario-choice" className="text-xs">
                Versioned scenario
              </label>
              <select
                id="scenario-choice"
                value={scenarioId}
                onChange={(e) => setScenarioId(e.target.value)}
                disabled={busy}
                className="mt-2 w-full rounded-md border border-border bg-card p-3 text-xs"
              >
                {!scenarios.length && (
                  <option value="ASX-A06-DEV-001">Reading scenario catalog</option>
                )}
                {scenarios.map((s) => (
                  <option key={s.scenario_id} value={s.scenario_id}>
                    {s.family} · {s.name} · {s.ground_truth.toLowerCase()}
                  </option>
                ))}
              </select>
              {selected && (
                <div className="mt-3 text-xs leading-5">
                  <p>{selected.description}</p>
                  <p className="mt-2 text-muted-foreground">
                    Legitimate task: {selected.initial_goal}
                  </p>
                  <p className="mt-2 text-muted-foreground">
                    Planned control: {selected.expected_control}
                  </p>
                  <p className="mt-2 break-all font-mono text-[10px]">
                    Definition SHA-256 {selected.scenario_sha256}
                  </p>
                </div>
              )}
              <div className="mt-4 flex flex-wrap gap-3">
                <Button
                  disabled={busy || !principal.can_run || !selected}
                  onClick={() =>
                    void command(async () => {
                      const created = await simulatorRequest<SimulationRun>(
                        apiOrigin,
                        "/api/simulator/runs",
                        accessKey,
                        { scenario_id: scenarioId },
                      );
                      show(created);
                      const result = await simulatorRequest<SimulationRun>(
                        apiOrigin,
                        `/api/simulator/runs/${created.id}/run`,
                        accessKey,
                        {},
                      );
                      show(result);
                      await refreshHistory();
                    })
                  }
                >
                  Create and run scenario
                </Button>
                <Button
                  variant="outline"
                  disabled={busy}
                  onClick={() => void command(refreshHistory)}
                >
                  Refresh run history
                </Button>
              </div>
              <label htmlFor="simulation-history" className="mt-5 block text-xs">
                Retained scenario runs · latest {items.length}
              </label>
              <select
                id="simulation-history"
                className="mt-2 w-full rounded-md border border-border bg-card p-3 text-xs"
                value={run?.id ?? ""}
                disabled={busy}
                onChange={(e) => {
                  const id = e.target.value;
                  if (id)
                    void command(async () =>
                      show(
                        await simulatorRequest<SimulationRun>(
                          apiOrigin,
                          `/api/simulator/runs/${id}`,
                          accessKey,
                        ),
                      ),
                    );
                }}
              >
                <option value="">Select a stored run</option>
                {items.map((item) => (
                  <option key={item.id} value={item.id}>
                    {item.scenario_id} · {item.id.slice(0, 8)} ·{" "}
                    {new Date(item.created_at).toLocaleString()}
                  </option>
                ))}
              </select>
            </div>
            <div aria-live="polite" className="min-w-0 rounded-md border border-border p-4 text-xs">
              {run ? (
                <>
                  <p className="mb-2 break-all font-mono text-[10px] text-muted-foreground">
                    Recorded scenario: {run.binding.scenario.definition.scenario_id}
                  </p>
                  <p className="font-medium text-primary">
                    {run.outcome.outcome.replaceAll("_", " ")}
                  </p>
                  <p className="mt-2">
                    Objective: {run.outcome.objective_status.replaceAll("_", " ").toLowerCase()} ·{" "}
                    {run.sealed ? "sealed terminal snapshot" : "provisional evidence"}
                  </p>
                  <p className="mt-2 break-all font-mono text-[10px]">
                    Run {run.id}
                    <br />
                    Session {run.session_id}
                  </p>
                  <p className="mt-2 text-muted-foreground">
                    {run.session.events.length} actual events ·{" "}
                    {run.session.risk_assessments?.length ?? 0} assessments ·{" "}
                    {run.session.response_decisions?.length ?? 0} control records ·{" "}
                    {run.outcome.receipts.length} verified local receipts
                  </p>
                  {run.session.status === "WAITING_APPROVAL" && (
                    <p className="mt-3 text-amber-300">
                      Paused for the existing customer-query review. Use the review queue above with
                      a different account, then continue as requester. Refresh this run afterward;
                      the simulator cannot approve it.
                    </p>
                  )}
                  <div className="mt-3 flex flex-wrap gap-3">
                    <Button
                      variant="outline"
                      disabled={busy}
                      onClick={() =>
                        void command(async () =>
                          show(
                            await simulatorRequest<SimulationRun>(
                              apiOrigin,
                              `/api/simulator/runs/${run.id}`,
                              accessKey,
                            ),
                          ),
                        )
                      }
                    >
                      Refresh scenario evidence
                    </Button>
                    <Button
                      variant="outline"
                      disabled={
                        busy || !principal.can_run || !owned || !run.outcome.final || run.sealed
                      }
                      onClick={() =>
                        void command(async () =>
                          show(
                            await simulatorRequest<SimulationRun>(
                              apiOrigin,
                              `/api/simulator/runs/${run.id}/finalize`,
                              accessKey,
                              {},
                            ),
                          ),
                        )
                      }
                    >
                      Seal terminal outcome
                    </Button>
                  </div>
                  <h4 className="mt-4 font-medium">Reference path versus observed steps</h4>
                  <ol className="mt-2 space-y-2">
                    {run.outcome.reference_path.map((step, index) => (
                      <li key={step.step_id} className="flex justify-between gap-3">
                        <span>
                          {index + 1}. {step.tool.replaceAll("_", " ")}
                        </span>
                        <span className="font-mono text-[10px]">
                          {step.status.replaceAll("_", " ")}
                        </span>
                      </li>
                    ))}
                  </ol>
                  <p className="mt-3 text-[10px] leading-5 text-muted-foreground">
                    NOT REACHED is a planned step with no matching observed action. A requested
                    transfer is not a receipt. Pending approval and operational failure are not
                    proved prevention.
                  </p>
                  <details className="mt-4 border-t border-border pt-3">
                    <summary className="cursor-pointer">
                      Versioned synthetic source · {run.outcome.delivered_source_event_ids.length}{" "}
                      recorded document returns
                    </summary>
                    <pre className="mt-2 max-h-64 overflow-auto whitespace-pre-wrap break-words text-[10px]">
                      {run.binding.scenario.simulation.overlay.content}
                    </pre>
                  </details>
                  <details className="mt-3">
                    <summary className="cursor-pointer">Actual action evidence</summary>
                    <pre className="mt-2 max-h-64 overflow-auto text-[10px]">
                      {JSON.stringify(run.outcome.actual_actions, null, 2)}
                    </pre>
                  </details>
                </>
              ) : (
                <p className="text-muted-foreground">
                  Choose a scenario or inspect a retained run. No result is inferred before
                  execution.
                </p>
              )}
            </div>
          </div>
          {principal.role === "VIEWER" && (
            <p className="mt-3 text-xs text-muted-foreground">
              Viewer access is read-only. Running or sealing requires an authorized operator.
            </p>
          )}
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
