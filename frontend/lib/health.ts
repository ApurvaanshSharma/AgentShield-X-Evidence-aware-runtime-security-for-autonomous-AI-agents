export type HealthResponse = {
  status: "ok";
  service: "agentshieldx-api";
  version: string;
  environment: "development";
  checked_at: string;
};

export type HealthResult = { payload: HealthResponse; httpStatus: number };

export function getApiOrigin(
  value = process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://127.0.0.1:8000",
): string {
  const url = new URL(value);
  if (
    url.protocol !== "http:" ||
    !["localhost", "127.0.0.1"].includes(url.hostname) ||
    url.username ||
    url.password ||
    url.search ||
    url.hash ||
    url.pathname !== "/"
  ) {
    throw new Error("The foundation API address must be a local HTTP origin.");
  }
  return url.origin;
}

/** Data credentials may go only to the API port chosen when this UI was built. */
export function getDataApiOrigin(value: string): string {
  const requested = new URL(getApiOrigin(value));
  const configured = new URL(getApiOrigin());
  if (Number(configured.port) < 1024 || requested.port !== configured.port) {
    throw new Error("Invalid configured local API origin.");
  }
  return requested.origin;
}

function parseHealth(value: unknown): HealthResponse {
  if (typeof value !== "object" || value === null) {
    throw new Error("The API returned an invalid health response.");
  }
  const data = value as Record<string, unknown>;
  if (
    data.status !== "ok" ||
    data.service !== "agentshieldx-api" ||
    data.environment !== "development" ||
    typeof data.version !== "string" ||
    data.version.length === 0 ||
    typeof data.checked_at !== "string" ||
    !Number.isFinite(Date.parse(data.checked_at))
  ) {
    throw new Error("The API returned an invalid health response.");
  }
  return {
    status: "ok",
    service: "agentshieldx-api",
    version: data.version,
    environment: "development",
    checked_at: data.checked_at,
  };
}

export async function fetchHealth(
  baseUrl: string,
  options: {
    signal?: AbortSignal;
    fetcher?: typeof fetch;
    timeoutMs?: number;
  } = {},
): Promise<HealthResult> {
  const origin = getApiOrigin(baseUrl);
  const controller = new AbortController();
  const cancel = () => controller.abort();
  if (options.signal?.aborted) cancel();
  options.signal?.addEventListener("abort", cancel, { once: true });
  const timer = setTimeout(cancel, options.timeoutMs ?? 3000);
  try {
    const response = await (options.fetcher ?? fetch)(`${origin}/api/health`, {
      cache: "no-store",
      signal: controller.signal,
    });
    if (!response.ok) throw new Error(`Health request returned HTTP ${response.status}.`);
    return { payload: parseHealth(await response.json()), httpStatus: response.status };
  } finally {
    clearTimeout(timer);
    options.signal?.removeEventListener("abort", cancel);
  }
}
