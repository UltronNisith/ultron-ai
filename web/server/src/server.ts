import { createServer } from "node:http";
import type { Server } from "node:http";

import type { ServerConfig } from "./config.js";
import {
  assertProductionBuild,
  createRequestHandler,
  type ApiRouteHandlers,
} from "./http.js";

export interface StartServerOptions {
  config: ServerConfig;
  production: boolean;
  publicDirectory?: string;
  apiHandlers?: Partial<ApiRouteHandlers>;
}

export async function startServer(options: StartServerOptions): Promise<Server> {
  let publicDirectory: string | undefined;
  if (options.production) {
    if (options.publicDirectory === undefined) {
      throw new Error("A production public directory is required.");
    }
    publicDirectory = await assertProductionBuild(options.publicDirectory);
  }

  const server = createServer(createRequestHandler({
    config: options.config,
    publicDirectory,
    apiHandlers: options.apiHandlers,
  }));

  return await new Promise<Server>((resolve, reject) => {
    const onError = (error: Error): void => {
      server.removeListener("listening", onListening);
      reject(error);
    };
    const onListening = (): void => {
      server.removeListener("error", onError);
      resolve(server);
    };
    server.once("error", onError);
    server.once("listening", onListening);
    server.listen(options.config.port, options.config.listenHost);
  });
}
