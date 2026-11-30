import { describe, expect, it } from "vitest";

import {
  ConfigurationError,
  DEFAULT_CHAT_IDLE_TIMEOUT_MS,
  DEFAULT_CHAT_OVERALL_TIMEOUT_MS,
  DEFAULT_MODEL_DISCOVERY_TIMEOUT_MS,
  DEFAULT_SHUTDOWN_TIMEOUT_MS,
  parseServerConfig,
} from "../../../web/server/src/config.js";

describe("parseServerConfig", () => {
  it("uses loopback-only defaults and bounded default timeouts", () => {
    const config = parseServerConfig({});

    expect(config.listenHost).toBe("127.0.0.1");
    expect(config.port).toBe(3000);
    expect([...config.allowedHosts]).toEqual([
      "127.0.0.1:3000",
      "localhost:3000",
      "[::1]:3000",
    ]);
    expect([...config.allowedOrigins]).toEqual([
      "http://127.0.0.1:3000",
      "http://localhost:3000",
      "http://[::1]:3000",
    ]);
    expect(config.ollamaBaseUrl.href).toBe("http://127.0.0.1:11434/");
    expect(config.timeouts).toEqual({
      modelDiscoveryMs: DEFAULT_MODEL_DISCOVERY_TIMEOUT_MS,
      chatIdleMs: DEFAULT_CHAT_IDLE_TIMEOUT_MS,
      chatOverallMs: DEFAULT_CHAT_OVERALL_TIMEOUT_MS,
      shutdownMs: DEFAULT_SHUTDOWN_TIMEOUT_MS,
    });
  });

  it("permits a wildcard listener and the fixed Ollama service only in explicit container configuration", () => {
    const config = parseServerConfig({
      WEB_CONTAINER_MODE: "1",
      WEB_LISTEN_HOST: "0.0.0.0",
      WEB_PORT: "3400",
      WEB_ALLOWED_HOSTS: "localhost:3400",
      WEB_ALLOWED_ORIGINS: "http://localhost:3400",
      OLLAMA_BASE_URL: "http://ollama:11434",
      WEB_MODEL_DISCOVERY_TIMEOUT_MS: "9000",
      WEB_CHAT_IDLE_TIMEOUT_MS: "100000",
      WEB_CHAT_OVERALL_TIMEOUT_MS: "200000",
      WEB_SHUTDOWN_TIMEOUT_MS: "9000",
    });

    expect(config.containerMode).toBe(true);
    expect(config.listenHost).toBe("0.0.0.0");
    expect(config.port).toBe(3400);
    expect(config.ollamaBaseUrl.href).toBe("http://ollama:11434/");
    expect(config.timeouts).toEqual({
      modelDiscoveryMs: 9000,
      chatIdleMs: 100000,
      chatOverallMs: 200000,
      shutdownMs: 9000,
    });
  });

  it.each([
    ["WEB_CONTAINER_MODE", { WEB_CONTAINER_MODE: "true" }],
    ["WEB_LISTEN_HOST", { WEB_LISTEN_HOST: "0.0.0.0" }],
    ["WEB_PORT", { WEB_PORT: "0" }],
    ["WEB_PORT", { WEB_PORT: "65536" }],
    ["WEB_ALLOWED_HOSTS", { WEB_ALLOWED_HOSTS: "example.com:3000" }],
    ["WEB_ALLOWED_HOSTS", { WEB_ALLOWED_HOSTS: "localhost:3000, localhost:3000" }],
    ["WEB_ALLOWED_ORIGINS", { WEB_ALLOWED_ORIGINS: "https://localhost:3000" }],
    ["WEB_ALLOWED_ORIGINS", { WEB_ALLOWED_ORIGINS: "http://localhost:4000" }],
    ["OLLAMA_BASE_URL", { OLLAMA_BASE_URL: "https://127.0.0.1:11434" }],
    ["OLLAMA_BASE_URL", { OLLAMA_BASE_URL: "http://example.com:11434" }],
    ["WEB_MODEL_DISCOVERY_TIMEOUT_MS", { WEB_MODEL_DISCOVERY_TIMEOUT_MS: "0" }],
    ["WEB_CHAT_IDLE_TIMEOUT_MS", { WEB_CHAT_IDLE_TIMEOUT_MS: "300001", WEB_CHAT_OVERALL_TIMEOUT_MS: "300000" }],
  ] satisfies Array<[string, NodeJS.ProcessEnv]>) (
    "rejects invalid %s configuration before startup",
    (setting, environment) => {
      expect(() => parseServerConfig(environment)).toThrowError(ConfigurationError);
      expect(() => parseServerConfig(environment)).toThrowError(new RegExp(`^${setting}:`));
    },
  );

  it("identifies an invalid secret-bearing URL without including the raw value", () => {
    const secretUrl = "http://operator:private-token@127.0.0.1:11434";

    expect(() => parseServerConfig({ OLLAMA_BASE_URL: secretUrl })).toThrowError(
      /^OLLAMA_BASE_URL:/,
    );
    try {
      parseServerConfig({ OLLAMA_BASE_URL: secretUrl });
    } catch (error) {
      expect(String(error)).not.toContain("private-token");
    }
  });
});
