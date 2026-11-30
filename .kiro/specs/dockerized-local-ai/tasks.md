# Implementation Plan: Dockerized Local AI

## Overview

Implement environment-driven runtime configuration and a shared standard-library Ollama client, refactor the existing Python tools without changing their host interfaces, add explicit model initialization, and package the runtime in a localhost-only Docker Compose stack with separate persistent model and index storage. Add PowerShell-ready operator documentation and automated unit, property, Compose, persistence, networking, and workflow validation.

## Tasks

- [x] 1. Build the shared runtime and Ollama client foundation
  - [x] 1.1 Create environment-based runtime configuration in `runtime_config.py`
    - Resolve the Ollama base URL and document, output, index, and Modelfile paths at runtime, normalize trailing URL separators, reject empty overrides, and retain all Project Root host defaults.
    - Expose bounded API wait and request timeout settings needed by normal CLI startup and initialization.
    - _Requirements: 4.4, 7.4, 7.5, 7.6, 7.7_

  - [x] 1.2 Create the standard-library Ollama API client in `ollama_client.py`
    - Implement version, tags, chat, embedding, pull, and create operations with endpoint construction, explicit timeouts, streaming support, JSON validation, and typed errors that retain operation, endpoint, and model context.
    - Add a reusable startup preflight that reports connection failures on stderr and supports immediate or bounded retry behavior.
    - _Requirements: 1.4, 2.1, 2.2, 2.3, 2.4, 2.5, 5.4, 7.7_

  - [ ]* 1.3 Write the property test for runtime endpoint resolution
    - **Property 1: Runtime endpoint resolution preserves mode defaults and explicit configuration**
    - Generate absent and valid URL overrides with trailing-separator variants and verify every derived API endpoint remains under the normalized base URL.
    - Run at least 100 generated cases and include the design-specified property traceability tag.
    - **Validates: Requirements 4.4, 7.4**

  - [ ]* 1.4 Write unit tests for runtime configuration and the Ollama client
    - Cover host path defaults, Docker path overrides, empty or invalid configuration, HTTP and transport failures, malformed JSON, missing fields, streaming chunks, stderr-safe error context, and successful representative responses using standard-library test doubles.
    - _Requirements: 1.4, 4.4, 7.4, 7.7_

- [x] 2. Refactor the existing Python command-line tools onto the shared runtime
  - [x] 2.1 Update `ask.py` to use runtime configuration and `OllamaClient`
    - Preserve the existing question and optional model arguments, system prompt behavior, default model, stdout response, and nonzero actionable failures.
    - Run startup preflight before the request while keeping the Host Mode command unchanged.
    - _Requirements: 1.4, 1.5, 5.3, 5.4, 7.2, 7.4, 7.7_

  - [x] 2.2 Update `chat.py` to use runtime configuration and `OllamaClient`
    - Preserve all existing arguments and interactive commands, use the configured output directory for atomic host-visible saves, and preflight Ollama before prompting.
    - On a mid-session request failure, remove the pending user message, report the error, and avoid committing an incomplete assistant response.
    - _Requirements: 1.4, 1.5, 3.6, 5.1, 5.2, 7.1, 7.4, 7.5, 7.7_

  - [x] 2.3 Update `doc_chat.py` for configurable paths, shared API calls, and safe index persistence
    - Preserve the rebuild, chat-model, and embedding-model arguments and the Host Mode default index location.
    - Rebuild missing, malformed, stale, model-mismatched, or explicitly invalidated indexes at the configured path; write through a sibling temporary file and replace atomically so failures retain the prior complete index.
    - Validate configured mount paths at use, retain clear empty-corpus behavior, and preflight Ollama before interactive input.
    - _Requirements: 1.4, 1.5, 3.3, 3.5, 3.7, 3.8, 5.5, 5.6, 5.7, 7.3, 7.4, 7.6, 7.7_

  - [ ]* 2.4 Write the property test for unreachable Ollama startup
    - **Property 2: Unreachable Ollama fails every CLI startup explicitly**
    - Generate transport failures and configured endpoints for ask, chat, and document chat; verify nonzero exit status and endpoint-specific connection errors before interactive input.
    - Run at least 100 generated cases and include the design-specified property traceability tag.
    - **Validates: Requirements 1.4**

  - [ ]* 2.5 Write the property test for Docker CLI argument forwarding
    - **Property 6: CLI arguments are forwarded without semantic change**
    - Generate valid model names, nonempty Unicode questions, and document-chat option combinations, then verify each parser receives the exact service-command tokens.
    - Run at least 100 generated cases and include the design-specified property traceability tag.
    - **Validates: Requirements 5.2, 5.3, 5.6**

  - [ ]* 2.6 Write the property test for document-index invalidation
    - **Property 7: Index rebuild selection matches invalidation inputs**
    - Generate all combinations of rebuild flag, index existence and decodability, fingerprints, and embedding model names; verify exact rebuild-versus-reuse behavior.
    - Run at least 100 generated cases and include the design-specified property traceability tag.
    - **Validates: Requirements 5.7**

  - [ ]* 2.7 Write regression unit tests for all three CLI workflows
    - Test argument compatibility, successful ask output, chat history rollback, configured output saves, document fingerprinting, atomic index replacement, stale and corrupt index recovery, invalid paths, empty corpora, and clean interrupt handling.
    - Assert default Host Mode commands, paths, models, source assets, and standard-library-only imports remain compatible.
    - _Requirements: 3.5, 3.6, 5.1, 5.4, 5.5, 5.7, 7.1, 7.2, 7.3, 7.5, 7.6, 7.7, 7.8_

- [x] 3. Implement explicit, repeatable model initialization
  - [x] 3.1 Create `init_models.py` as the initialization entry point
    - Wait for API readiness within the configured bound, pull `llama3.2:3b` and `nomic-embed-text` in order, read the configured Modelfile, create `teddy-local`, then verify the normalized required-model set through the tags API.
    - Make reruns safe without deleting models or volumes, print concise progress and success output, and return nonzero with operation and model context on every failure.
    - _Requirements: 2.1, 2.2, 2.3, 2.4, 2.5, 2.6, 2.7, 2.8_

  - [ ]* 3.2 Write the property test for initialization readiness ordering
    - **Property 3: Initialization never prepares models before readiness**
    - Generate readiness failure/success sequences and deadline exhaustion; verify no pull or create starts before readiness and no model operation runs after timeout.
    - Run at least 100 generated cases and include the design-specified property traceability tag.
    - **Validates: Requirements 2.1**

  - [ ]* 3.3 Write the property test for required-model readiness
    - **Property 4: Readiness is equivalent to required-model set inclusion**
    - Generate tag listings in arbitrary order with aliases and extras; verify success exactly when all three normalized required names are present.
    - Run at least 100 generated cases and include the design-specified property traceability tag.
    - **Validates: Requirements 2.5, 2.6**

  - [ ]* 3.4 Write the property test for initialization failure context
    - **Property 5: Initialization failures retain operation and model context**
    - Inject transport, HTTP, decoding, file, and availability failures at every operation; verify nonzero exit, no later operations, and required operation/model details.
    - Run at least 100 generated cases and include the design-specified property traceability tag.
    - **Validates: Requirements 2.7**

  - [ ]* 3.5 Write example-based unit tests for model initialization
    - Verify exact pull/create/readiness order, Modelfile content in the create request, successful repeat execution, timeout behavior, canonical tag handling, concise output, and preservation of existing Host Mode build files.
    - _Requirements: 2.1, 2.2, 2.3, 2.4, 2.5, 2.6, 2.7, 2.8, 7.8_

- [x] 4. Checkpoint - Ensure all tests pass
  - Ensure all tests pass, ask the user if questions arise.

- [x] 5. Add the Docker image and Compose runtime
  - [x] 5.1 Create the root `Dockerfile` and `.dockerignore`
    - Pin the Python major/minor slim image, create the writable index directory for UID 10001, run as a non-root user, use `/workspace` and the `python` entry point, and install no third-party packages.
    - Exclude repository metadata, specifications, caches, generated outputs/indexes, documents, and local model data from the build context.
    - _Requirements: 1.5, 3.7, 7.7, 7.8_

  - [x] 5.2 Create `compose.yaml` with `ollama`, `init`, and `cli` services
    - Pin the compatible official Ollama image; bind its API only to `127.0.0.1:11434`; add an in-image-capable API health check and healthy-service dependencies for both one-shot tools.
    - Configure internal `http://ollama:11434` access, read-only source and document binds, read/write output bind, separate model and document-index named volumes, non-restarting tool profiles, and project-root/path interpolation compatible with Windows paths containing spaces.
    - Ensure `init` runs `init_models.py`, `cli` accepts script/argument overrides, model downloads remain explicit, and normal shutdown preserves both named volumes.
    - _Requirements: 1.1, 1.2, 1.3, 1.5, 2.8, 3.1, 3.2, 3.3, 3.4, 3.7, 3.8, 4.1, 4.2, 4.3, 4.4, 5.1, 5.3, 5.5_

  - [ ]* 5.3 Write automated static contract tests for image and Compose files
    - Validate effective services, profile lifecycle, healthy dependencies, pinned images, non-root Python runtime, localhost-only publication, private service DNS, mount access modes, named-volume separation, configured container paths, and absence of `network_mode: host` or automatically triggered initialization.
    - Build and inspect the Python image to verify the entry point, writable index target, source-by-bind design, and absence of installed project dependencies.
    - _Requirements: 1.1, 1.2, 1.3, 3.1, 3.3, 3.4, 3.7, 4.1, 4.4, 7.7_

  - [ ]* 5.4 Write automated preservation and Python smoke tests
    - Compile all Python sources and verify existing setup scripts, batch launchers, build scripts, prompt files, Modelfile, documents, and output content remain present and unmodified by Docker setup.
    - Check Host Mode modules continue to import only the Python standard library.
    - _Requirements: 7.7, 7.8_

- [x] 6. Add PowerShell-ready operation guidance
  - [x] 6.1 Update `README.md` with Docker Mode lifecycle and troubleshooting commands
    - Document Project Root PowerShell commands to start Ollama, run explicit initialization, launch chat, ask, and document chat with optional arguments, inspect status/logs, and stop with `docker compose down` without volume deletion.
    - Explain multi-word question quoting, interactive TTY behavior, first-run internet needs, localhost-only API access, persistent model/index storage, bind-mounted document/output locations, paths with spaces, rerunning initialization, nonzero failures, and retained logs.
    - Keep the current Host Mode setup and command documentation intact so Docker remains optional.
    - _Requirements: 2.8, 3.2, 3.5, 3.6, 3.8, 4.1, 4.2, 4.3, 5.1, 5.2, 5.3, 5.5, 5.6, 6.1, 6.2, 6.3, 6.4, 6.5, 6.6, 7.1, 7.2, 7.3, 7.8_

  - [ ]* 6.2 Write documentation contract tests for PowerShell commands
    - Parse the Docker Mode command blocks and verify all required lifecycle/workflow commands exist, use PowerShell and Docker Compose syntax only, preserve argument quoting, omit Bash-only syntax, and never add `-v` or `--volumes` to the stop command.
    - Verify troubleshooting retains diagnostic logs and Host Mode command forms remain documented.
    - _Requirements: 6.1, 6.2, 6.3, 6.4, 6.5, 6.6, 7.1, 7.2, 7.3_

- [ ] 7. Add automated Docker end-to-end validation
  - [ ]* 7.1 Create a PowerShell Compose configuration and image validation script
    - Run non-interactive `docker compose config` and image build/inspection checks from the Project Root, assert the effective loopback port, service dependencies, profiles, internal endpoint, access modes, and named volumes, and verify interpolation for Windows paths containing spaces.
    - Return nonzero with the failed assertion while leaving Compose diagnostics available.
    - _Requirements: 1.1, 1.2, 1.3, 3.1, 3.3, 3.4, 3.7, 4.1, 4.4, 6.5, 6.6_

  - [ ]* 7.2 Create a PowerShell initialization and persistence validation script
    - Start Ollama, wait for health, run initialization twice, assert all required tags, stop without deleting volumes, recreate the stack, and verify the model set persists without another required initialization run.
    - Build a Docker document index, replace the one-shot CLI container, recreate the stack, and verify the unchanged corpus reuses the index stored in the separate document-index volume.
    - _Requirements: 2.1, 2.2, 2.3, 2.4, 2.5, 2.6, 2.8, 3.1, 3.2, 3.7, 3.8, 6.2, 6.4_

  - [ ]* 7.3 Create a PowerShell CLI and bind-mount workflow validation script
    - Exercise one-shot ask output and controlled noninteractive chat/document-chat sessions with model, embedding-model, and rebuild arguments; verify the exact supplied options reach each Python tool.
    - Add and modify a temporary Markdown document and verify index invalidation; save a chat and verify its JSON appears in host `outputs`; restore or remove every test fixture in cleanup code.
    - _Requirements: 3.3, 3.5, 3.6, 5.1, 5.2, 5.3, 5.4, 5.5, 5.6, 5.7_

  - [ ]* 7.4 Create a PowerShell networking and failure-path validation script
    - Verify the host API succeeds through localhost, the effective listener and Compose binding do not expose port 11434 on a non-loopback interface, and tool containers use Compose DNS rather than the host publication.
    - Exercise controlled unavailable-API, missing-model, initialization, and mount-path failures; assert nonzero status and actionable stderr while preserving `docker compose logs ollama` for diagnosis.
    - _Requirements: 1.4, 2.7, 4.1, 4.2, 4.3, 4.4, 6.6_

- [x] 8. Final checkpoint - Ensure all tests pass
  - Ensure all tests pass, ask the user if questions arise.

## Notes

- Tasks marked with `*` are optional test tasks and can be skipped for a faster implementation; all core implementation and configuration tasks remain required.
- Property tasks correspond one-to-one with the seven correctness properties in the design and require at least 100 generated cases without adding runtime dependencies to the application.
- Docker integration scripts must use bounded waits, noninteractive commands, and cleanup that preserves diagnostic logs and named volumes unless a test-created fixture is explicitly removed.
- The plan changes no existing host command shape and does not implement or deploy the feature.

## Task Dependency Graph

```json
{
  "waves": [
    { "id": 0, "tasks": ["1.1"] },
    { "id": 1, "tasks": ["1.2"] },
    { "id": 2, "tasks": ["1.3", "1.4", "2.1", "2.2", "2.3"] },
    { "id": 3, "tasks": ["2.4", "2.5", "2.6", "2.7", "3.1"] },
    { "id": 4, "tasks": ["3.2", "3.3", "3.4", "3.5"] },
    { "id": 5, "tasks": ["4"] },
    { "id": 6, "tasks": ["5.1"] },
    { "id": 7, "tasks": ["5.2"] },
    { "id": 8, "tasks": ["5.3", "5.4", "6.1"] },
    { "id": 9, "tasks": ["6.2", "7.1"] },
    { "id": 10, "tasks": ["7.2", "7.3", "7.4"] },
    { "id": 11, "tasks": ["8"] }
  ]
}
```
