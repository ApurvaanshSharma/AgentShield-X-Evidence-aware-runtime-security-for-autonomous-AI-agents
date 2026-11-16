"use client";

import { useEffect, useRef, useState } from "react";
import { useOperator } from "@/components/operator-context";
import { artifactRequest } from "@/lib/artifact";

/** Download as a file: artifact text is never executed as page content. */
export function ArtifactDownload({
  origin,
  path,
  name,
  children,
  className,
}: {
  origin: string;
  path: string;
  name: string;
  children: React.ReactNode;
  className?: string;
}) {
  const { accessKey } = useOperator();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(false);
  const active = useRef<AbortController | null>(null);
  useEffect(() => {
    // Changing identity or resource cancels an in-flight download.
    void accessKey;
    void path;
    setBusy(false);
    setError(false);
    return () => {
      active.current?.abort();
      active.current = null;
    };
  }, [accessKey, path]);
  async function download() {
    if (active.current) return;
    const request = new AbortController();
    active.current = request;
    setBusy(true);
    setError(false);
    try {
      const blob = await artifactRequest(origin, path, accessKey, { signal: request.signal });
      if (active.current !== request || request.signal.aborted) return;
      const url = URL.createObjectURL(blob);
      const anchor = document.createElement("a");
      anchor.href = url;
      anchor.download = name;
      anchor.click();
      setTimeout(() => URL.revokeObjectURL(url), 1000);
    } catch {
      if (active.current === request && !request.signal.aborted) setError(true);
    } finally {
      if (active.current === request) {
        active.current = null;
        setBusy(false);
      }
    }
  }
  return (
    <>
      <button type="button" className={className} onClick={download} disabled={busy || !accessKey}>
        {busy ? "Downloading…" : children}
      </button>
      {error && <span role="alert">Download unavailable. Check your sign-in and retry.</span>}
    </>
  );
}
