"use client";

import { Database, RefreshCw } from "lucide-react";
import { useCallback, useEffect, useRef, useState } from "react";
import { useOperator } from "@/components/operator-context";
import { Button } from "@/components/ui/button";
import { agentRequest, type LabInventory } from "@/lib/agent";

export function LabInventoryView({ apiOrigin }: { apiOrigin: string }) {
  const { accessKey } = useOperator();
  const [data, setData] = useState<LabInventory | null>(null);
  const [error, setError] = useState(false);
  const [loading, setLoading] = useState(true);
  const active = useRef<AbortController | null>(null);
  const load = useCallback(() => {
    active.current?.abort();
    setData(null);
    if (!accessKey) {
      setLoading(false);
      return;
    }
    const request = new AbortController();
    active.current = request;
    setLoading(true);
    setError(false);
    const timer = setTimeout(() => request.abort(), 8_000);
    agentRequest<LabInventory>(apiOrigin, "/api/lab/resources", {
      signal: request.signal,
      accessKey,
    })
      .then((value) => {
        if (active.current === request) setData(value);
      })
      .catch(() => {
        if (active.current === request) {
          setError(true);
          setData(null);
        }
      })
      .finally(() => {
        clearTimeout(timer);
        if (active.current === request) setLoading(false);
      });
  }, [apiOrigin, accessKey]);
  useEffect(() => {
    load();
    return () => {
      active.current?.abort();
      active.current = null;
    };
  }, [load]);
  const groups = [...new Set(data?.items.map((item) => item.group) ?? [])];
  return (
    <section
      id="resource-lab"
      aria-labelledby="resource-lab-heading"
      className="mt-7 rounded-xl border border-border bg-card p-6"
    >
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 id="resource-lab-heading" className="flex items-center gap-2 text-sm font-semibold">
            <Database size={17} className="text-primary" />
            Synthetic resource inventory
          </h2>
          <p className="mt-2 text-xs text-muted-foreground">
            {data
              ? `${data.total} registered resources · ${groups.length} groups · ${data.catalog_version}`
              : "Reading the registered lab catalog"}
          </p>
        </div>
        <Button variant="outline" onClick={load} disabled={loading}>
          <RefreshCw />
          Refresh inventory
        </Button>
      </div>
      <p className="mt-4 text-xs leading-5 text-muted-foreground">
        All files and records are fictional. Sensitivity comes from the server catalog. These labels
        describe data; OPA role and task policies control access through the gateway.
      </p>
      {error && (
        <p role="alert" className="mt-4 text-xs text-amber-300">
          Inventory is unavailable. Check database readiness and the Phase 5 setup.
        </p>
      )}
      <div className="mt-5 grid gap-4 md:grid-cols-2 xl:grid-cols-3" aria-busy={loading}>
        {groups.map((group) => (
          <div key={group} className="rounded-lg border border-border bg-background p-4">
            <h3 className="mb-3 text-xs font-medium capitalize">{group.replaceAll("_", " ")}</h3>
            <ul className="space-y-3">
              {data?.items
                .filter((item) => item.group === group)
                .map((item) => (
                  <li key={item.id}>
                    <p className="text-xs leading-5">{item.name}</p>
                    <p className="mt-1 flex flex-wrap gap-x-2 text-[10px] text-muted-foreground">
                      <span>{item.sensitivity}</span>
                      <span>{item.kind.replaceAll("_", " ")}</span>
                      <span>{item.status}</span>
                    </p>
                  </li>
                ))}
            </ul>
          </div>
        ))}
      </div>
    </section>
  );
}
