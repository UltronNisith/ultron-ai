import { fileURLToPath } from "node:url";

import { ConfigurationError, parseServerConfig } from "./config.js";
import { ProductionBuildError } from "./http.js";
import { startServer } from "./server.js";

async function main(): Promise<void> {
  // Configuration is intentionally parsed before any build check or listener creation.
  const config = parseServerConfig(process.env);
  const developmentMode = process.env.WEB_DEV_MODE === "1";
  const publicDirectory = fileURLToPath(new URL("../public", import.meta.url));
  const server = await startServer({
    config,
    production: !developmentMode,
    publicDirectory,
  });

  const address = server.address();
  const port = typeof address === "object" && address !== null ? address.port : config.port;
  console.info(`Web backend listening on http://${config.listenHost}:${port}`);

  const stop = (): void => {
    server.close((error) => {
      if (error !== undefined) {
        process.exitCode = 1;
      }
    });
  };
  process.once("SIGINT", stop);
  process.once("SIGTERM", stop);
}

main().catch((error: unknown) => {
  if (error instanceof ConfigurationError || error instanceof ProductionBuildError) {
    console.error(`[web:start] ${error.message}`);
  } else if (error instanceof Error) {
    console.error(`[web:start] Server startup failed: ${error.message}`);
  } else {
    console.error("[web:start] Server startup failed.");
  }
  process.exitCode = 1;
});
