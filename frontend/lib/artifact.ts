import { getDataApiOrigin } from "./health.ts";

const uuid = "[0-9a-f]{8}-[0-9a-f]{4}-[1-5][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}";
const paths = new RegExp(
  `^/api/(?:dashboard/pipelines/${uuid}/reports/${uuid}/${uuid}|sessions/${uuid}/(?:report|behavior)|lab/receipts/${uuid}/${uuid}|incidents/${uuid}|telemetry/traces/[0-9a-f]{32}|events\\?session_id=${uuid}&trace_id=[0-9a-f]{32}&limit=100)$`,
);
const limit = 4_000_000;

/** Read one stored artifact with header-only identity and a strict size bound. */
export async function artifactRequest(
  origin: string,
  path: string,
  accessKey: string,
  options: { signal?: AbortSignal; fetcher?: typeof fetch; timeoutMs?: number } = {},
): Promise<Blob> {
  const base = getDataApiOrigin(origin);
  if (!paths.test(path) || !/^[0-9a-f]{64}$/.test(accessKey)) {
    throw new Error("Sign in to download a valid stored artifact.");
  }
  const controller = new AbortController();
  const cancel = () => controller.abort();
  options.signal?.addEventListener("abort", cancel, { once: true });
  if (options.signal?.aborted) cancel();
  const timer = setTimeout(cancel, options.timeoutMs ?? 8000);
  try {
    const response = await (options.fetcher ?? fetch)(`${base}${path}`, {
      headers: { Authorization: `Bearer ${accessKey}` },
      credentials: "omit",
      redirect: "error",
      cache: "no-store",
      signal: controller.signal,
    });
    if (!response.ok || !response.body) throw new Error("Artifact unavailable.");
    const type = response.headers.get("content-type")?.split(";")[0];
    const expected =
      path.endsWith("/report") || path.includes("/reports/") ? "text/plain" : "application/json";
    if (type !== expected || Number(response.headers.get("content-length") ?? 0) > limit) {
      await response.body.cancel();
      throw new Error("Invalid artifact.");
    }
    const reader = response.body.getReader();
    const chunks: Uint8Array<ArrayBuffer>[] = [];
    let size = 0;
    try {
      while (true) {
        const { value, done } = await reader.read();
        if (controller.signal.aborted) throw new Error("Artifact read cancelled.");
        if (done) break;
        size += value.byteLength;
        if (size > limit) throw new Error("Artifact too large.");
        chunks.push(new Uint8Array(value));
      }
    } finally {
      await reader.cancel();
      reader.releaseLock();
    }
    return new Blob(chunks, { type: expected });
  } catch {
    throw new Error("Download could not be confirmed. Check your sign-in and try again.");
  } finally {
    clearTimeout(timer);
    options.signal?.removeEventListener("abort", cancel);
  }
}
