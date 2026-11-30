# Design Document: Dockerized Local AI

## Overview

The feature adds a Docker Compose deployment around the existing standard-library Python tools and preserves their current host execution mode. Docker Compose manages an Ollama runtime, an explicit model initialization job, and an on-demand Python CLI container. The host publishes Ollama only on `127.0.0.1:11434`; containers use Compose DNS and the private service port instead of routing through the host binding.

The design keeps initialization explicit. Starting Ollama does not silently download models. An operator starts the runtime, invokes the initialization job once, and may then run chat, one-shot question, and document-chat commands. Ollama models and the Docker-mode document index use separate named volumes. Windows project directories for documents and outputs use bind mounts so host edits and generated conversations remain directly visible under `C:\App\LoAI`.

The Python tools gain environment-based endpoint and path configuration while retaining their existing command-line interfaces and host defaults. They continue to use only Python's standard library.

### Goals

- Build one Compose project with `ollama`, `init`, and `cli` services.
- Gate initialization and CLI execution on Ollama API health.
- Prepare and verify `llama3.2:3b`, `nomic-embed-text`, and `teddy-local` through an explicit, repeatable job.
- Persist model and index data independently and expose host document/output directories safely.
- Preserve all existing host commands, defaults, scripts, launchers, prompts, and content.
- Produce actionable nonzero failures without automatically destroying diagnostic containers or logs.

### Non-Goals

- Installing Docker Desktop or changing Windows firewall policy.
- Providing a browser UI or exposing Ollama to other computers.
- Automatically running initialization during every stack startup.
- Sharing one document index file between Host Mode and Docker Mode.
- Replacing the current Python standard-library HTTP implementation with a third-party client.

## Architecture

```mermaid
flowchart LR
    Operator[PowerShell operator]
    HostTool[Host-mode Python tool]
    HostPort[127.0.0.1:11434]

    subgraph Compose[Docker Compose project]
        CLI[cli service\nPython CLI image]
        Init[init service\nPython CLI image]
        Ollama[ollama service\nOllama image]
        Network[private default network]
        Models[(ollama-models volume)]
        Index[(document-index volume)]
    end

    Docs[C:\\App\\LoAI\\docs_to_chat]
    Outputs[C:\\App\\LoAI\\outputs]
    Source[C:\\App\\LoAI source]

    Operator --> CLI
    Operator --> Init
    Operator --> HostTool
    HostTool --> HostPort --> Ollama
    CLI --> Network --> Ollama
    Init --> Network --> Ollama
    Ollama --- Models
    CLI --- Index
    Source -. read-only bind .-> CLI
    Source -. read-only bind .-> Init
    Docs -. read-only bind .-> CLI
    CLI -. read/write bind .-> Outputs
```

### Runtime Flow

1. `docker compose up -d ollama` creates the private network and starts Ollama.
2. Ollama listens on `0.0.0.0:11434` inside its container so peer containers can connect. Compose publishes that port as `127.0.0.1:11434:11434`, restricting host-side access to loopback.
3. The health check calls the local Ollama API from inside the Ollama container. Compose changes the service to `healthy` only after the check passes.
4. `docker compose run --rm init` starts only after `ollama` is healthy. It waits independently for `/api/version`, pulls the two required models in order, creates `teddy-local` from the mounted `Modelfile`, and verifies all required model names through `/api/tags`.
5. `docker compose run --rm cli ...` starts a selected Python tool only after `ollama` is healthy. The tool performs its own API preflight so a service that fails after Compose dependency evaluation still produces an immediate, actionable nonzero failure.

The Compose dependency is necessary but not sufficient for correctness. Compose handles startup ordering; each one-shot process owns its runtime failure behavior.

## Container Images and Dockerfiles

### Ollama Runtime Image

The `ollama` service uses an explicitly pinned compatible `ollama/ollama` image tag rather than `latest`. Its image is not rebuilt locally. It receives:

- `OLLAMA_HOST=0.0.0.0:11434` for container-network reachability.
- The `ollama-models` named volume at `/root/.ollama`.
- A localhost-only published port.
- A health check against its API, implemented with a command available in the selected pinned image. The implementation must verify image capabilities during validation; it must not assume `curl` or PowerShell exists.

Pinning makes image upgrades deliberate and keeps validation reproducible. The implementation records the chosen tag in `compose.yaml`.

### Python CLI Image

A root-level `Dockerfile` builds the shared image used by `cli` and `init`:

```dockerfile
FROM python:3.12-slim

RUN useradd --create-home --uid 10001 loai \
    && mkdir -p /var/lib/loai \
    && chown -R loai:loai /var/lib/loai

WORKDIR /workspace
USER loai
ENTRYPOINT ["python"]
```

The final implementation may use the current supported Python 3 minor version, but it must pin the major/minor image line. No packages are installed with `pip`. Project source is supplied by a read-only Project Root bind mount, so container commands execute the same `chat.py`, `ask.py`, and `doc_chat.py` files that Host Mode uses. The writable named-volume target is created and owned before switching to the non-root user.

A `.dockerignore` excludes `.git`, `.kiro`, generated outputs, the Docker-mode index, caches, and local model data from build context. The image contains only the Python runtime and filesystem setup; user documents and model data never enter an image layer.

## Compose Services

The root `compose.yaml` defines the following services and top-level named volumes.

| Service | Lifecycle | Image/build | Dependency | Purpose |
|---|---|---|---|---|
| `ollama` | Long-running | Pinned official Ollama image | None | Serves model APIs and owns model storage |
| `init` | One-shot | Shared Python CLI image | `ollama: service_healthy` | Pulls, creates, and verifies required models |
| `cli` | One-shot, command overridden by operator | Shared Python CLI image | `ollama: service_healthy` | Runs `chat.py`, `ask.py`, or `doc_chat.py` |

`init` and `cli` use a Compose profile such as `tools`, preventing `docker compose up -d ollama` from creating an idle CLI container. `docker compose run --rm init` and `docker compose run --rm cli ...` address those services explicitly. Neither service restarts automatically. Ollama may use `restart: unless-stopped` so a Docker Desktop restart restores the local runtime without triggering model downloads.

### Dependency and Readiness Behavior

The `depends_on` conditions for `init` and `cli` use `condition: service_healthy`. The Ollama health check verifies API acceptance, not model presence. This distinction permits first-time initialization before models exist.

The application-level preflight uses a bounded timeout and retry interval configured for initialization. Normal CLI commands use a short one-time or bounded preflight before prompting for input. A healthy API with missing requested models remains an application/model error rather than a connection error.

Initialization uses this state sequence:

```mermaid
stateDiagram-v2
    [*] --> WaitingForAPI
    WaitingForAPI --> PullingBase: API ready
    WaitingForAPI --> Failed: timeout or invalid response
    PullingBase --> PullingEmbedding: llama3.2:3b available
    PullingBase --> Failed: pull failed
    PullingEmbedding --> CreatingCustom: nomic-embed-text available
    PullingEmbedding --> Failed: pull failed
    CreatingCustom --> Verifying: teddy-local created
    CreatingCustom --> Failed: create failed
    Verifying --> Ready: all required names present
    Verifying --> Failed: API error or missing model
    Ready --> [*]
    Failed --> [*]
```

The model operations are idempotent at the workflow level. Re-running initialization may ask Ollama to ensure the same tags exist and recreate `teddy-local`, but it does not clear the model volume and does not require the workflow before every later command.

## Internal Networking and Host Binding

Compose uses its project-scoped default bridge network. The `ollama` service name is the only hostname used by Docker-mode clients:

```text
Docker Mode: http://ollama:11434
Host Mode:   http://localhost:11434
```

The port mapping is expressed with an explicit host IP:

```yaml
ports:
  - "127.0.0.1:11434:11434"
```

No `network_mode: host`, external network, or `extra_hosts` entry is used. `cli` and `init` do not publish ports. Their requests stay on the Compose network. The localhost publication supports host tools and local diagnostics but is not the path used by container tools.

Loopback binding is the primary remote-access control. Validation must inspect the effective Compose configuration and the host listener. A second-host connection test is recommended when the test environment permits it because a same-host test cannot fully simulate remote routing.

## Components and Interfaces

### Runtime Configuration

A new standard-library module, `runtime_config.py`, centralizes environment parsing and path resolution. All defaults are resolved at process startup rather than module import where practical, which makes tests deterministic.

| Environment variable | Host default | Docker value | Use |
|---|---|---|---|
| `OLLAMA_BASE_URL` | `http://localhost:11434` | `http://ollama:11434` | Base URL for version, tags, chat, embed, pull, and create APIs |
| `LOAI_DOCS_DIR` | `<Project Root>/docs_to_chat` | `/data/docs` | Document source directory |
| `LOAI_OUTPUTS_DIR` | `<Project Root>/outputs` | `/data/outputs` | Saved conversation directory |
| `LOAI_INDEX_PATH` | `<Project Root>/index.json` | `/var/lib/loai/index.json` | Document index file |
| `LOAI_MODELFILE` | `<Project Root>/Modelfile` | `/workspace/Modelfile` | Custom model definition used by initialization |
| `LOAI_API_WAIT_SECONDS` | implementation default | e.g. `120` for `init` | Bounded API readiness wait |

`OLLAMA_BASE_URL` is normalized by removing trailing slashes before API paths are appended. It is a base URL, not a full `/api/chat` URL. Empty environment values are rejected with a configuration error rather than silently producing an invalid request URL.

The other variables accept absolute paths. Host defaults derive from `Path(__file__).resolve().parent`, preserving Project Root behavior even when the current working directory differs. Docker values are absolute Linux paths established by Compose mounts. The implementation validates required readability/writability at the point of use and names the configured path in errors.

### HTTP Client

A small `ollama_client.py` module uses `urllib.request` and `json` only. It exposes operations such as:

```python
class OllamaClient:
    def version(self) -> dict: ...
    def tags(self) -> set[str]: ...
    def chat(self, model: str, messages: list[dict], stream: bool) -> object: ...
    def embed(self, model: str, text: str) -> list[float]: ...
    def pull(self, model: str) -> None: ...
    def create(self, model: str, modelfile: str) -> None: ...
```

The client builds every endpoint from the configured base URL, applies explicit timeouts, checks HTTP status, decodes JSON, and converts transport, timeout, HTTP, malformed JSON, and missing-field failures into typed application exceptions. Exceptions retain operation, endpoint, and model context without including document contents or prompts.

Streaming chat remains line-oriented. The client rejects malformed chunks and preserves already displayed text only as terminal output; it does not append an incomplete assistant message to conversation history.

### CLI Interfaces

Existing argument shapes remain unchanged:

```text
python chat.py [--model MODEL]
python ask.py [--model MODEL] QUESTION
python doc_chat.py [--rebuild] [--model MODEL] [--embed-model MODEL]
```

Docker Mode changes only the invocation prefix:

```powershell
docker compose run --rm cli chat.py --model teddy-local
docker compose run --rm cli ask.py --model teddy-local "Explain AWS VPC in five lines"
docker compose run --rm cli doc_chat.py --rebuild --model teddy-local --embed-model nomic-embed-text
```

Because the image entrypoint is `python`, the first service argument is the script path. Compose passes all subsequent tokens unchanged. PowerShell quoting is required for a multi-word question so it remains one positional argument. `docker compose run` attaches stdin and a TTY for the interactive tools; operators must not use `-T` for chat or document chat.

The documented lifecycle commands are:

```powershell
docker compose up -d ollama
docker compose run --rm init
docker compose run --rm cli chat.py
docker compose run --rm cli ask.py "Reply with: offline works"
docker compose run --rm cli doc_chat.py
docker compose down
```

`docker compose down` intentionally omits `--volumes`/`-v`; named volumes survive. Failed one-shot commands are not followed by automatic teardown, so `docker compose ps`, `docker compose logs ollama`, and terminal stderr remain available for diagnosis.

## Storage Design

### Mount Matrix

| Source | Target | Access | Consumer | Purpose |
|---|---|---|---|---|
| `ollama-models` named volume | `/root/.ollama` | Read/write | `ollama` | Model manifests and blobs |
| `document-index` named volume | `/var/lib/loai` | Read/write | `cli` | Docker-mode `index.json` |
| `${LOAI_PROJECT_ROOT:-.}` bind | `/workspace` | Read-only | `cli`, `init` | Current Project Root source, prompts, and Modelfile |
| `${LOAI_DOCS_HOST_PATH:-./docs_to_chat}` bind | `/data/docs` | Read-only | `cli` | Host-managed `.txt` and `.md` documents |
| `${LOAI_OUTPUTS_HOST_PATH:-./outputs}` bind | `/data/outputs` | Read/write | `cli` | Host-visible saved conversations |

The dedicated document and output binds are explicit even though the Project Root is also mounted. This avoids writing through the read-only source mount and makes each data flow auditable.

### Windows Bind Mounts

Relative defaults are resolved by Docker Compose from the directory containing `compose.yaml`, so normal use from `C:\App\LoAI` needs no drive-specific YAML. Optional `LOAI_PROJECT_ROOT`, `LOAI_DOCS_HOST_PATH`, and `LOAI_OUTPUTS_HOST_PATH` interpolation allows another absolute Windows path without changing the file. Paths containing spaces are set in `.env` or PowerShell environment variables and are passed through Compose interpolation, not concatenated in shell scripts.

Docker Desktop must have access to the selected drive. A missing, unshared, or wrongly typed path must fail during container creation or explicit startup validation; the application must not silently create an unintended in-container replacement directory.

Documents are read-only in the container because document chat does not need to edit source material. Outputs are read/write. The index named volume is not bind-mounted to the host and remains separate from both directories.

## Data Models

### Document Index Model

The existing JSON shape remains compatible:

```json
{
  "embed_model": "nomic-embed-text",
  "fingerprint": "sha256-hex",
  "items": [
    {"file": "WELCOME.md", "text": "...", "vec": [0.1, -0.2]}
  ]
}
```

Index validity is determined by three inputs:

- The index file exists and contains valid expected fields.
- Its fingerprint equals the current sorted document filename/content fingerprint.
- Its `embed_model` equals the requested embedding model.

`--rebuild` overrides all reuse conditions. Missing, malformed, stale, or model-mismatched indexes rebuild at the configured `LOAI_INDEX_PATH`. Index writes use a temporary sibling file followed by `Path.replace` so an interrupted rebuild does not destroy the last complete index. Host Mode defaults to `<Project Root>/index.json`; Docker Mode points to the named volume.

## Model Initialization

A new `init_models.py` entry point runs in the shared Python image and uses `OllamaClient`. Its fixed workflow is:

1. Poll `/api/version` until success or `LOAI_API_WAIT_SECONDS` expires.
2. Request a non-streaming pull of `llama3.2:3b` and confirm the operation completes.
3. Request a non-streaming pull of `nomic-embed-text` and confirm the operation completes.
4. Read `/workspace/Modelfile` and request creation of `teddy-local`.
5. Fetch `/api/tags`, normalize returned model/tag names, and verify the required set is a subset of available names.
6. Print a concise success summary and exit `0`.

The initializer never deletes tags or volumes. Each error reports the operation and affected model, for example `pull failed for nomic-embed-text` or `readiness check failed: missing teddy-local`, and exits nonzero. Progress response bodies are not dumped wholesale because they can be large; the final relevant server error is retained.

The custom model is built from `Modelfile`, which already incorporates the project system prompt. Existing `build-my-model.ps1` and `build-my-model.bat` remain the Host Mode rebuild path. Docker initialization does not rewrite either the Modelfile or prompt.

## Host-Mode Backward Compatibility

The Python refactor changes constants into configuration-derived values but leaves every existing CLI option and default model unchanged. With no environment overrides:

- All API calls use `http://localhost:11434`.
- `chat.py /save` writes under `<Project Root>/outputs`.
- `doc_chat.py` reads `<Project Root>/docs_to_chat` and writes `<Project Root>/index.json`.
- `python .\chat.py`, `python .\ask.py`, and `python .\doc_chat.py` retain their current argument syntax.
- Imports remain within the Python standard library.

Docker-related files are additive. `SETUP.ps1`, batch launchers, build scripts, `prompts`, `Modelfile`, `docs_to_chat`, and `outputs` are not renamed, replaced, or removed. Host and Docker model stores are intentionally independent unless an operator explicitly configures otherwise.

## Error Handling

### Error Categories

| Category | Detection | User-facing behavior | Exit behavior |
|---|---|---|---|
| Invalid configuration | Empty/malformed base URL, invalid path | Name variable and invalid value without exposing sensitive content | Nonzero before API work |
| Ollama unavailable | Refusal, DNS error, timeout, failed preflight | Identify configured endpoint and connection failure | Nonzero for all CLI/init entry points |
| Ollama API failure | Non-2xx or malformed JSON | Identify operation, endpoint, and model when applicable | Nonzero for one-shot work; interactive query returns to prompt only after successful startup |
| Missing model | API model-not-found or readiness set difference | Name missing model and recommend initialization | Nonzero |
| Initialization timeout | API never becomes ready in bound | Report wait operation, endpoint, and elapsed bound | Nonzero |
| Mount/path failure | Missing docs, unreadable Modelfile, unwritable outputs/index | Name logical resource and configured path | Nonzero |
| Empty document corpus | No `.txt` or `.md` items | Preserve current clear message | Nonzero |
| Corrupt/stale index | JSON/schema/fingerprint/model mismatch | Rebuild; if rebuild fails, retain prior complete file and report cause | Nonzero on failed rebuild |
| User interrupt | `Ctrl+C`, EOF | Print newline and stop cleanly | Zero after established interactive session |

`chat.py` currently catches request failures inside the loop and can eventually return zero. The implementation adds a startup preflight that exits nonzero when Ollama is unavailable before interaction begins. If Ollama fails after a successful startup, the current user message is removed from history, an error is printed, and the session may continue. This preserves interactive usability while satisfying startup failure semantics.

All CLI errors go to stderr. Successful model output and normal prompts go to stdout. Compose does not catch or replace process exit codes, so PowerShell receives the Python process result.

## Correctness Properties

*A property is a characteristic or behavior that should hold true across all valid executions of a system, essentially a formal statement about what the system should do. Properties connect the requirements to machine-verifiable behavior across generated inputs.*

The reflection step consolidated the three tool-specific argument-forwarding candidates into one property because exact token preservation is the same invariant for chat, ask, and document chat. Connection failures and initialization failures remain separate because one concerns all CLI startup paths while the other must attribute a particular initialization operation and model. Readiness set inclusion, API wait ordering, endpoint resolution, and index rebuild selection each validate distinct logic and are not implied by another property.

### Property 1: Runtime endpoint resolution preserves mode defaults and explicit configuration

For any runtime environment with no `OLLAMA_BASE_URL`, resolving the Ollama base URL yields `http://localhost:11434`; for any valid explicit base URL, resolution yields that URL with only trailing separators normalized, and every derived API URL remains under that base.

**Validates: Requirements 4.4, 7.4**

### Property 2: Unreachable Ollama fails every CLI startup explicitly

For any CLI entry point and any configured endpoint whose transport fails during startup preflight, the process terminates with a nonzero status and its error identifies an Ollama connection failure and the configured endpoint.

**Validates: Requirements 1.4**

### Property 3: Initialization never prepares models before readiness

For any finite sequence of failed API readiness attempts followed by a successful attempt, initialization performs no pull or create operation before that success and begins model preparation only afterward; for any sequence with no success before the configured deadline, initialization performs no model operation and fails nonzero.

**Validates: Requirements 2.1**

### Property 4: Readiness is equivalent to required-model set inclusion

For any Ollama model listing in any order and with any additional model tags, the readiness check succeeds exactly when `llama3.2:3b`, `nomic-embed-text`, and `teddy-local` are all present after canonical tag normalization, and successful initialization returns zero.

**Validates: Requirements 2.5, 2.6**

### Property 5: Initialization failures retain operation and model context

For any initialization operation and any injected transport, HTTP, decoding, or availability failure at that operation, initialization returns nonzero, does not execute later operations, and reports the failed operation plus its model name when the operation targets a model.

**Validates: Requirements 2.7**

### Property 6: CLI arguments are forwarded without semantic change

For any valid model names, any nonempty Unicode question accepted as one shell argument, and any combination of document-chat options, parsing the arguments passed through the Docker CLI service yields exactly the supplied chat model, question, embedding model, and rebuild flag for the selected tool.

**Validates: Requirements 5.2, 5.3, 5.6**

### Property 7: Index rebuild selection matches invalidation inputs

For any combination of explicit rebuild flag, index existence, stored and current document fingerprints, stored and requested embedding model names, and decodable index state, document chat rebuilds exactly when rebuild is requested or the index is missing, malformed, stale, or associated with a different embedding model; otherwise it reuses the index unchanged.

**Validates: Requirements 5.7**

## Testing Strategy

Validation combines static Compose checks, standard unit tests, property tests, container integration tests, and Windows host acceptance tests. Infrastructure and external Ollama behavior are not property-tested; they use a small number of representative integration runs.

### Static and Smoke Validation

- Run `docker compose config` and inspect effective services, profiles, health conditions, port host IP, network use, volume targets, and bind-mount access modes.
- Build the Python image with `docker compose build cli` and verify it contains no installed project package dependencies.
- Check that existing scripts, launchers, prompts, Modelfile, document content, and output content remain present.
- Run `python -m compileall` on the Python sources and inspect imports for standard-library-only Host Mode.
- Verify documented PowerShell blocks contain no Bash-only syntax and that the stop command omits `-v` and `--volumes`.

### Unit Tests

Example-based tests cover fixed orchestration and errors:

- Pull order is base model, embedding model, then custom model creation, then readiness.
- The create request includes the mounted Modelfile content and targets `teddy-local`.
- Ask prints a representative successful response.
- Host default paths remain Project Root `docs_to_chat`, `outputs`, and `index.json`.
- Atomic index replacement retains the prior index when a rebuild fails.
- Malformed API JSON, missing response fields, empty corpora, invalid paths, and user interruption produce their designed results.

### Property-Based Tests

Each property test runs at least 100 generated cases and includes a traceability tag in this exact form:

```text
Feature: dockerized-local-ai, Property 1: Runtime endpoint resolution preserves mode defaults and explicit configuration
```

Property tests mock HTTP and process termination so they remain fast and do not make Docker or model calls. Generators cover URLs with and without trailing separators, Unicode questions, model tag variants, readiness response sequences, injected failure positions, and all index invalidation combinations.

### Compose Integration Tests

- Start from no running project and verify a CLI invocation starts Ollama, waits for health, and uses `ollama:11434` internally.
- Verify `http://localhost:11434/api/version` succeeds from Windows while the host listener is bound only to `127.0.0.1`.
- Run initialization and verify all three tags. Run it again to confirm repeatability.
- Execute a controlled failing initialization/API scenario and verify nonzero status, actionable stderr, and retained `docker compose logs ollama` output.
- Stop with `docker compose down`, recreate, and verify model and document-index named volumes retain data.
- Build an index, replace the one-shot CLI container, and verify an unchanged corpus reuses the stored index.
- Run representative chat, ask, and document-chat commands, including model and rebuild options.

### Windows Bind-Mount Acceptance Tests

From `C:\App\LoAI` in PowerShell:

- Add and modify a temporary `.md` file under `docs_to_chat`; verify Docker document chat sees the new fingerprint and rebuilds.
- Save a Docker chat conversation; verify the JSON appears under host `outputs`.
- Use a Project Root path containing spaces through the optional host-path variables and verify Compose mounts the intended directories.
- Verify Docker Desktop reports a clear mount failure for an unavailable/unshared drive rather than allowing an unintended internal directory.
- Confirm no listener exists on a non-loopback host address for port 11434; where possible, attempt a connection from a second host and expect rejection.

### Host Compatibility Regression

With Docker-specific environment variables unset, run the existing command forms and verify localhost API use, model option handling, output location, and Project Root index behavior. Run `SETUP.ps1`, launchers, and model-build scripts only in an appropriate manual acceptance environment because they install/start software or mutate the Modelfile; automated tests instead verify their preservation and command compatibility.

## Requirement Traceability

| Requirement area | Design sections |
|---|---|
| 1. Docker Compose Stack | Architecture; Container Images and Dockerfiles; Compose Services; Error Handling |
| 2. Explicit Initialization | Dependency and Readiness Behavior; Model Initialization; Correctness Properties 3-5 |
| 3. Persistent Models and Project Data | Storage Design; Windows Bind Mounts; Document Index Model |
| 4. Localhost-Only Ollama Access | Internal Networking and Host Binding; Correctness Property 1 |
| 5. Containerized Terminal Workflows | CLI Interfaces; HTTP Client; Document Index Model; Correctness Properties 6-7 |
| 6. PowerShell Operator Commands | CLI Interfaces; Error Handling; Testing Strategy |
| 7. Host-Mode Compatibility | Runtime Configuration; Host-Mode Backward Compatibility; Correctness Property 1 |
