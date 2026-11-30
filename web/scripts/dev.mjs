import { spawn } from "node:child_process";
import { fileURLToPath } from "node:url";

const projectRoot = fileURLToPath(new URL("../..", import.meta.url));
const childDefinitions = [
  {
    name: "client",
    entryPoint: "node_modules/vite/bin/vite.js",
    arguments: ["--host", "127.0.0.1", "--port", "5173", "--strictPort"],
  },
  {
    name: "server",
    entryPoint: "node_modules/tsx/dist/cli.mjs",
    arguments: ["watch", "web/server/src/index.ts"],
  },
];

const children = childDefinitions.map(({ name, entryPoint, arguments: childArguments }) => ({
  name,
  process: spawn(process.execPath, [entryPoint, ...childArguments], {
    cwd: projectRoot,
    env: name === "server"
      ? { ...process.env, WEB_DEV_MODE: "1" }
      : process.env,
    stdio: "inherit",
  }),
}));

let shuttingDown = false;
let requestedExitCode = 0;
let forceStopTimer;

function finishWhenStopped() {
  if (children.every((child) => child.process.exitCode !== null || child.process.signalCode !== null)) {
    clearTimeout(forceStopTimer);
    process.exitCode = requestedExitCode;
  }
}

function stopChildren(exitCode, signal = "SIGTERM") {
  if (shuttingDown) {
    return;
  }

  shuttingDown = true;
  requestedExitCode = exitCode;

  for (const child of children) {
    if (child.process.exitCode === null && child.process.signalCode === null) {
      child.process.kill(signal);
    }
  }

  forceStopTimer = setTimeout(() => {
    for (const child of children) {
      if (child.process.exitCode === null && child.process.signalCode === null) {
        child.process.kill("SIGKILL");
      }
    }
  }, 5_000);
  forceStopTimer.unref();

  finishWhenStopped();
}

for (const child of children) {
  child.process.once("error", (error) => {
    console.error(`[web:dev] ${child.name} failed to start: ${error.message}`);
    stopChildren(1);
  });

  child.process.once("exit", (code, signal) => {
    if (!shuttingDown) {
      const result = signal === null ? `code ${code ?? 1}` : `signal ${signal}`;
      console.error(`[web:dev] ${child.name} exited with ${result}.`);
      stopChildren(code === 0 ? 1 : (code ?? 1));
      return;
    }

    finishWhenStopped();
  });
}

process.once("SIGINT", () => stopChildren(0, "SIGINT"));
process.once("SIGTERM", () => stopChildren(0));
