import { createReadStream } from "node:fs";
import { lstat, realpath } from "node:fs/promises";
import type { IncomingMessage, RequestListener, ServerResponse } from "node:http";
import { extname, relative, resolve, sep } from "node:path";

import type { ServerConfig } from "./config.js";

const API_PATHS = new Set(["/api/health", "/api/models", "/api/chat"]);
const CONTENT_SECURITY_POLICY = [
  "default-src 'self'",
  "script-src 'self'",
  "style-src 'self'",
  "img-src 'self'",
  "font-src 'self'",
  "connect-src 'self'",
  "object-src 'none'",
  "base-uri 'self'",
  "form-action 'self'",
  "frame-ancestors 'none'",
].join("; ");

const CONTENT_TYPES: Readonly<Record<string, string>> = {
  ".css": "text/css; charset=utf-8",
  ".gif": "image/gif",
  ".html": "text/html; charset=utf-8",
  ".ico": "image/x-icon",
  ".jpeg": "image/jpeg",
  ".jpg": "image/jpeg",
  ".js": "text/javascript; charset=utf-8",
  ".json": "application/json; charset=utf-8",
  ".png": "image/png",
  ".svg": "image/svg+xml",
  ".txt": "text/plain; charset=utf-8",
  ".webp": "image/webp",
  ".woff": "font/woff",
  ".woff2": "font/woff2",
};

export class ProductionBuildError extends Error {
  constructor() {
    super("Production build is missing or invalid. Run npm run web:build before starting the server.");
    this.name = "ProductionBuildError";
  }
}

export interface ApiRouteHandlers {
  models(request: IncomingMessage, response: ServerResponse): void | Promise<void>;
  chat(request: IncomingMessage, response: ServerResponse): void | Promise<void>;
}

export interface RequestHandlerOptions {
  config: ServerConfig;
  publicDirectory?: string;
  apiHandlers?: Partial<ApiRouteHandlers>;
}

function applySecurityHeaders(response: ServerResponse): void {
  response.setHeader("Content-Security-Policy", CONTENT_SECURITY_POLICY);
  response.setHeader("Cross-Origin-Opener-Policy", "same-origin");
  response.setHeader("Permissions-Policy", "camera=(), geolocation=(), microphone=()");
  response.setHeader("Referrer-Policy", "no-referrer");
  response.setHeader("X-Content-Type-Options", "nosniff");
  response.setHeader("X-Frame-Options", "DENY");
}

function sendJson(
  response: ServerResponse,
  statusCode: number,
  body: unknown,
  additionalHeaders: Readonly<Record<string, string>> = {},
): void {
  const payload = JSON.stringify(body);
  response.statusCode = statusCode;
  response.setHeader("Cache-Control", "no-store");
  response.setHeader("Content-Type", "application/json; charset=utf-8");
  response.setHeader("Content-Length", Buffer.byteLength(payload));
  for (const [name, value] of Object.entries(additionalHeaders)) {
    response.setHeader(name, value);
  }
  response.end(payload);
}

function sendError(
  response: ServerResponse,
  statusCode: number,
  code: "invalid_request" | "not_found" | "method_not_allowed" | "internal_error",
  message: string,
  additionalHeaders: Readonly<Record<string, string>> = {},
): void {
  sendJson(response, statusCode, { error: { code, message } }, additionalHeaders);
}

function singleHeader(value: string | string[] | undefined): string | undefined {
  return typeof value === "string" ? value : undefined;
}

function handlePreflight(
  request: IncomingMessage,
  response: ServerResponse,
  config: ServerConfig,
): void {
  const origin = singleHeader(request.headers.origin);
  const host = singleHeader(request.headers.host);
  const requestedMethod = singleHeader(request.headers["access-control-request-method"]);
  const requestedHeaders = singleHeader(request.headers["access-control-request-headers"]);

  let originAuthority: string | undefined;
  if (origin !== undefined) {
    try {
      originAuthority = new URL(origin).host;
    } catch {
      originAuthority = undefined;
    }
  }

  if (
    origin === undefined
    || !config.allowedOrigins.has(origin)
    || host === undefined
    || !config.allowedHosts.has(host)
    || originAuthority !== host
    || requestedMethod !== "POST"
    || requestedHeaders === undefined
    || requestedHeaders.trim().toLowerCase() !== "content-type"
  ) {
    sendError(response, 403, "invalid_request", "Preflight request was rejected.");
    return;
  }

  response.statusCode = 204;
  response.setHeader("Access-Control-Allow-Headers", "Content-Type");
  response.setHeader("Access-Control-Allow-Methods", "POST");
  response.setHeader("Access-Control-Allow-Origin", origin);
  response.setHeader("Access-Control-Max-Age", "600");
  response.setHeader("Cache-Control", "no-store");
  response.setHeader("Vary", "Origin");
  response.end();
}

async function handleApi(
  request: IncomingMessage,
  response: ServerResponse,
  pathname: string,
  hasQuery: boolean,
  options: RequestHandlerOptions,
): Promise<void> {
  if (!API_PATHS.has(pathname) || hasQuery) {
    sendError(response, 404, "not_found", "API route was not found.");
    return;
  }

  if (request.method === "OPTIONS") {
    handlePreflight(request, response, options.config);
    return;
  }

  if (request.method !== "POST") {
    sendError(
      response,
      405,
      "method_not_allowed",
      "Method is not allowed for this API route.",
      { Allow: "POST, OPTIONS" },
    );
    return;
  }

  if (pathname === "/api/health") {
    sendJson(response, 200, { status: "ok" });
    return;
  }

  const handler = pathname === "/api/models"
    ? options.apiHandlers?.models
    : options.apiHandlers?.chat;
  if (handler === undefined) {
    sendError(response, 503, "internal_error", "The local AI operation is not available.");
    return;
  }
  await handler(request, response);
}

function decodedStaticPath(rawPathname: string): string | undefined {
  let pathname: string;
  try {
    pathname = decodeURIComponent(rawPathname);
  } catch {
    return undefined;
  }
  if (
    !pathname.startsWith("/")
    || pathname.startsWith("//")
    || pathname.includes("\0")
    || pathname.includes("\\")
  ) {
    return undefined;
  }
  const segments = pathname.split("/");
  if (
    segments.some((segment) => segment === "." || segment === ".." || segment.startsWith("."))
    || pathname.toLowerCase().endsWith(".map")
  ) {
    return undefined;
  }
  return pathname;
}

function isWithin(root: string, candidate: string): boolean {
  const relation = relative(root, candidate);
  return relation === "" || (!relation.startsWith(`..${sep}`) && relation !== ".." && !relation.startsWith(sep));
}

async function regularFileWithin(root: string, candidate: string): Promise<string | undefined> {
  if (!isWithin(root, candidate)) {
    return undefined;
  }
  try {
    const metadata = await lstat(candidate);
    if (!metadata.isFile() || metadata.isSymbolicLink()) {
      return undefined;
    }
    const canonicalCandidate = await realpath(candidate);
    if (!isWithin(root, canonicalCandidate)) {
      return undefined;
    }
    return canonicalCandidate;
  } catch {
    return undefined;
  }
}

async function sendFile(
  request: IncomingMessage,
  response: ServerResponse,
  filename: string,
): Promise<void> {
  const metadata = await lstat(filename);
  const contentType = CONTENT_TYPES[extname(filename).toLowerCase()] ?? "application/octet-stream";
  response.statusCode = 200;
  response.setHeader("Content-Type", contentType);
  response.setHeader("Content-Length", metadata.size);
  response.setHeader(
    "Cache-Control",
    filename.endsWith(`${sep}index.html`) ? "no-cache" : "public, max-age=31536000, immutable",
  );
  if (request.method === "HEAD") {
    response.end();
    return;
  }

  await new Promise<void>((resolveStream, rejectStream) => {
    const stream = createReadStream(filename);
    stream.once("error", rejectStream);
    response.once("finish", resolveStream);
    response.once("close", resolveStream);
    stream.pipe(response);
  });
}

async function handleStatic(
  request: IncomingMessage,
  response: ServerResponse,
  rawPathname: string,
  publicDirectory: string | undefined,
): Promise<void> {
  if (request.method !== "GET" && request.method !== "HEAD") {
    sendError(
      response,
      405,
      "method_not_allowed",
      "Method is not allowed for static content.",
      { Allow: "GET, HEAD" },
    );
    return;
  }
  if (publicDirectory === undefined) {
    sendError(response, 404, "not_found", "Resource was not found.");
    return;
  }

  const pathname = decodedStaticPath(rawPathname);
  if (pathname === undefined) {
    sendError(response, 404, "not_found", "Resource was not found.");
    return;
  }

  const root = await realpath(publicDirectory);
  const requestedPath = pathname === "/"
    ? resolve(root, "index.html")
    : resolve(root, `.${pathname}`);
  const requestedFile = await regularFileWithin(root, requestedPath);
  if (requestedFile !== undefined) {
    await sendFile(request, response, requestedFile);
    return;
  }

  const requestedMetadata = await lstat(requestedPath).catch(() => undefined);
  const isNavigationPath = requestedMetadata === undefined
    && extname(pathname) === ""
    && !pathname.endsWith("/");
  if (isNavigationPath) {
    const indexFile = await regularFileWithin(root, resolve(root, "index.html"));
    if (indexFile !== undefined) {
      await sendFile(request, response, indexFile);
      return;
    }
  }

  sendError(response, 404, "not_found", "Resource was not found.");
}

function rawPathFromTarget(target: string): string {
  const queryIndex = target.indexOf("?");
  return queryIndex === -1 ? target : target.slice(0, queryIndex);
}

export function createRequestHandler(options: RequestHandlerOptions): RequestListener {
  return (request, response) => {
    applySecurityHeaders(response);

    void (async () => {
      const target = request.url ?? "/";
      const rawPathname = rawPathFromTarget(target);
      let decodedPath: string;
      try {
        decodedPath = decodeURIComponent(rawPathname);
      } catch {
        sendError(response, 404, "not_found", "Resource was not found.");
        return;
      }

      if (decodedPath === "/api" || decodedPath.startsWith("/api/")) {
        await handleApi(request, response, decodedPath, target.includes("?"), options);
        return;
      }
      await handleStatic(request, response, rawPathname, options.publicDirectory);
    })().catch(() => {
      if (!response.headersSent) {
        sendError(response, 500, "internal_error", "The local server could not complete the request.");
      } else {
        response.destroy();
      }
    });
  };
}

export async function assertProductionBuild(publicDirectory: string): Promise<string> {
  let canonicalRoot: string;
  try {
    const rootMetadata = await lstat(publicDirectory);
    if (!rootMetadata.isDirectory() || rootMetadata.isSymbolicLink()) {
      throw new ProductionBuildError();
    }
    canonicalRoot = await realpath(publicDirectory);
    const indexFile = await regularFileWithin(canonicalRoot, resolve(canonicalRoot, "index.html"));
    if (indexFile === undefined) {
      throw new ProductionBuildError();
    }
  } catch (error) {
    if (error instanceof ProductionBuildError) {
      throw error;
    }
    throw new ProductionBuildError();
  }
  return canonicalRoot;
}
