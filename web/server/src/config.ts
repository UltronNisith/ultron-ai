import { isIP } from "node:net";

export const DEFAULT_MODEL_DISCOVERY_TIMEOUT_MS = 10_000;
export const DEFAULT_CHAT_IDLE_TIMEOUT_MS = 120_000;
export const DEFAULT_CHAT_OVERALL_TIMEOUT_MS = 300_000;
export const DEFAULT_SHUTDOWN_TIMEOUT_MS = 10_000;

const TIMEOUT_SETTINGS = {
  WEB_MODEL_DISCOVERY_TIMEOUT_MS: {
    defaultValue: DEFAULT_MODEL_DISCOVERY_TIMEOUT_MS,
    maximum: 60_000,
  },
  WEB_CHAT_IDLE_TIMEOUT_MS: {
    defaultValue: DEFAULT_CHAT_IDLE_TIMEOUT_MS,
    maximum: 600_000,
  },
  WEB_CHAT_OVERALL_TIMEOUT_MS: {
    defaultValue: DEFAULT_CHAT_OVERALL_TIMEOUT_MS,
    maximum: 1_800_000,
  },
  WEB_SHUTDOWN_TIMEOUT_MS: {
    defaultValue: DEFAULT_SHUTDOWN_TIMEOUT_MS,
    maximum: 60_000,
  },
} as const;

type TimeoutEnvironmentName = keyof typeof TIMEOUT_SETTINGS;

export interface ServerTimeouts {
  modelDiscoveryMs: number;
  chatIdleMs: number;
  chatOverallMs: number;
  shutdownMs: number;
}

export interface ServerConfig {
  listenHost: string;
  port: number;
  allowedHosts: ReadonlySet<string>;
  allowedOrigins: ReadonlySet<string>;
  containerMode: boolean;
  ollamaBaseUrl: URL;
  timeouts: ServerTimeouts;
}

export class ConfigurationError extends Error {
  readonly setting: string;

  constructor(setting: string, rule: string) {
    super(`${setting}: ${rule}`);
    this.name = "ConfigurationError";
    this.setting = setting;
  }
}

function fail(setting: string, rule: string): never {
  throw new ConfigurationError(setting, rule);
}

function parseContainerMode(value: string | undefined): boolean {
  if (value === undefined || value === "" || value === "0") {
    return false;
  }
  if (value === "1") {
    return true;
  }
  return fail("WEB_CONTAINER_MODE", "must be unset, 0, or 1");
}

function isLoopbackHostname(hostname: string): boolean {
  if (hostname === "localhost") {
    return true;
  }
  const unwrapped = hostname.startsWith("[") && hostname.endsWith("]")
    ? hostname.slice(1, -1)
    : hostname;
  const family = isIP(unwrapped);
  return (family === 4 && unwrapped.startsWith("127.")) || (family === 6 && unwrapped === "::1");
}

function parseListenHost(value: string | undefined, containerMode: boolean): string {
  const host = value ?? "127.0.0.1";
  if (host === "localhost" || isLoopbackHostname(host)) {
    return host;
  }
  if (containerMode && (host === "0.0.0.0" || host === "::")) {
    return host;
  }
  return fail(
    "WEB_LISTEN_HOST",
    "must be a loopback host, or a wildcard address when WEB_CONTAINER_MODE=1",
  );
}

function parsePort(value: string | undefined): number {
  const source = value ?? "3000";
  if (!/^[1-9]\d*$/.test(source)) {
    return fail("WEB_PORT", "must be an integer from 1 through 65535");
  }
  const port = Number(source);
  if (!Number.isSafeInteger(port) || port > 65_535) {
    return fail("WEB_PORT", "must be an integer from 1 through 65535");
  }
  return port;
}

function parseLocalAuthority(authority: string, setting: string): string {
  if (
    authority.length === 0
    || /\s/.test(authority)
    || authority.includes("/")
    || authority.includes("\\")
    || authority.includes("@")
    || authority.includes("?")
    || authority.includes("#")
  ) {
    return fail(setting, "must contain only canonical loopback authorities");
  }

  let parsed: URL;
  try {
    parsed = new URL(`http://${authority}/`);
  } catch {
    return fail(setting, "must contain only canonical loopback authorities");
  }

  if (
    parsed.host !== authority
    || parsed.username !== ""
    || parsed.password !== ""
    || !isLoopbackHostname(parsed.hostname)
  ) {
    return fail(setting, "must contain only canonical loopback authorities");
  }
  if (parsed.port !== "") {
    const port = Number(parsed.port);
    if (!Number.isInteger(port) || port < 1 || port > 65_535) {
      return fail(setting, "must contain authorities with valid ports");
    }
  }
  return authority;
}

function parseAllowedHosts(value: string | undefined, port: number): ReadonlySet<string> {
  const source = value ?? `127.0.0.1:${port},localhost:${port},[::1]:${port}`;
  if (source.length === 0 || /\s/.test(source)) {
    return fail("WEB_ALLOWED_HOSTS", "must be a nonempty comma-separated authority list without whitespace");
  }
  const entries = source.split(",");
  if (entries.some((entry) => entry.length === 0)) {
    return fail("WEB_ALLOWED_HOSTS", "must not contain empty entries");
  }
  return new Set(entries.map((entry) => parseLocalAuthority(entry, "WEB_ALLOWED_HOSTS")));
}

function parseAllowedOrigin(origin: string, allowedHosts: ReadonlySet<string>): string {
  let parsed: URL;
  try {
    parsed = new URL(origin);
  } catch {
    return fail("WEB_ALLOWED_ORIGINS", "must contain only exact HTTP loopback origins");
  }

  if (
    parsed.protocol !== "http:"
    || parsed.origin !== origin
    || parsed.pathname !== "/"
    || parsed.search !== ""
    || parsed.hash !== ""
    || parsed.username !== ""
    || parsed.password !== ""
    || !isLoopbackHostname(parsed.hostname)
    || !allowedHosts.has(parsed.host)
  ) {
    return fail(
      "WEB_ALLOWED_ORIGINS",
      "must contain exact HTTP loopback origins whose authorities are allowed hosts",
    );
  }
  return origin;
}

function parseAllowedOrigins(
  value: string | undefined,
  port: number,
  allowedHosts: ReadonlySet<string>,
): ReadonlySet<string> {
  const source = value ?? `http://127.0.0.1:${port},http://localhost:${port},http://[::1]:${port}`;
  if (source.length === 0 || /\s/.test(source)) {
    return fail("WEB_ALLOWED_ORIGINS", "must be a nonempty comma-separated origin list without whitespace");
  }
  const entries = source.split(",");
  if (entries.some((entry) => entry.length === 0)) {
    return fail("WEB_ALLOWED_ORIGINS", "must not contain empty entries");
  }
  return new Set(entries.map((entry) => parseAllowedOrigin(entry, allowedHosts)));
}

function parseOllamaBaseUrl(value: string | undefined): URL {
  const source = value ?? "http://127.0.0.1:11434";
  let parsed: URL;
  try {
    parsed = new URL(source);
  } catch {
    return fail("OLLAMA_BASE_URL", "must be an HTTP origin for loopback or the ollama service");
  }

  if (
    parsed.protocol !== "http:"
    || parsed.origin !== source
    || parsed.pathname !== "/"
    || parsed.search !== ""
    || parsed.hash !== ""
    || parsed.username !== ""
    || parsed.password !== ""
    || (!isLoopbackHostname(parsed.hostname) && parsed.hostname !== "ollama")
  ) {
    return fail("OLLAMA_BASE_URL", "must be an HTTP origin for loopback or the ollama service");
  }
  return parsed;
}

function parseTimeout(environment: NodeJS.ProcessEnv, name: TimeoutEnvironmentName): number {
  const definition = TIMEOUT_SETTINGS[name];
  const source = environment[name];
  if (source === undefined) {
    return definition.defaultValue;
  }
  if (!/^[1-9]\d*$/.test(source)) {
    return fail(name, `must be a positive integer no greater than ${definition.maximum}`);
  }
  const timeout = Number(source);
  if (!Number.isSafeInteger(timeout) || timeout > definition.maximum) {
    return fail(name, `must be a positive integer no greater than ${definition.maximum}`);
  }
  return timeout;
}

export function parseServerConfig(environment: NodeJS.ProcessEnv = process.env): ServerConfig {
  const containerMode = parseContainerMode(environment.WEB_CONTAINER_MODE);
  const listenHost = parseListenHost(environment.WEB_LISTEN_HOST, containerMode);
  const port = parsePort(environment.WEB_PORT);
  const allowedHosts = parseAllowedHosts(environment.WEB_ALLOWED_HOSTS, port);
  const allowedOrigins = parseAllowedOrigins(environment.WEB_ALLOWED_ORIGINS, port, allowedHosts);
  const ollamaBaseUrl = parseOllamaBaseUrl(environment.OLLAMA_BASE_URL);
  const timeouts: ServerTimeouts = {
    modelDiscoveryMs: parseTimeout(environment, "WEB_MODEL_DISCOVERY_TIMEOUT_MS"),
    chatIdleMs: parseTimeout(environment, "WEB_CHAT_IDLE_TIMEOUT_MS"),
    chatOverallMs: parseTimeout(environment, "WEB_CHAT_OVERALL_TIMEOUT_MS"),
    shutdownMs: parseTimeout(environment, "WEB_SHUTDOWN_TIMEOUT_MS"),
  };

  if (timeouts.chatIdleMs > timeouts.chatOverallMs) {
    return fail("WEB_CHAT_IDLE_TIMEOUT_MS", "must not exceed WEB_CHAT_OVERALL_TIMEOUT_MS");
  }

  return {
    listenHost,
    port,
    allowedHosts,
    allowedOrigins,
    containerMode,
    ollamaBaseUrl,
    timeouts,
  };
}
