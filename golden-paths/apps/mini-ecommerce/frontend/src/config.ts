export interface ClientConfig {
  clientId: string;
  apiScope: string;
  apiBaseUrl: string;
  pollIntervalMs: number;
}

const uuid = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

export class ConfigError extends Error {}

type Environment = Partial<Record<string, string | undefined>>;

function isHttpsOrLocal(url: URL): boolean {
  return url.protocol === "https:" || (url.protocol === "http:" && url.hostname === "localhost");
}

export function readConfig(env: Environment): ClientConfig {
  const clientId = env.VITE_ENTRA_SPA_CLIENT_ID ?? "";
  const apiScope = env.VITE_ENTRA_API_SCOPE ?? "";
  const apiBaseUrl = (env.VITE_API_BASE_URL || "/api/v1").replace(/\/+$/, "");
  const pollIntervalMs = Number(env.VITE_POLL_INTERVAL_MS ?? 15000);

  let scope: URL;
  try {
    scope = new URL(apiScope);
  } catch {
    throw new ConfigError("VITE_ENTRA_API_SCOPE must be an api:// or https:// scope URI.");
  }
  if (
    !uuid.test(clientId) ||
    !["api:", "https:"].includes(scope.protocol) ||
    scope.pathname.length < 2 ||
    scope.search ||
    scope.hash
  ) {
    throw new ConfigError(
      "Set VITE_ENTRA_SPA_CLIENT_ID (GUID) and VITE_ENTRA_API_SCOPE (api://<api-app>/access_as_user).",
    );
  }
  if (apiBaseUrl.startsWith("/")) {
    if (apiBaseUrl.startsWith("//")) throw new ConfigError("VITE_API_BASE_URL is invalid.");
  } else {
    let base: URL;
    try {
      base = new URL(apiBaseUrl);
    } catch {
      throw new ConfigError("VITE_API_BASE_URL is invalid.");
    }
    if (!isHttpsOrLocal(base)) throw new ConfigError("VITE_API_BASE_URL must use https.");
  }
  if (!Number.isFinite(pollIntervalMs) || pollIntervalMs < 1000) {
    throw new ConfigError("VITE_POLL_INTERVAL_MS must be at least 1000.");
  }
  return { clientId, apiScope, apiBaseUrl, pollIntervalMs };
}
