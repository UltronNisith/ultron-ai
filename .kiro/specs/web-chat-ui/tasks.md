# Implementation Plan: Web Chat UI

## Overview

Implement the TypeScript web chat feature incrementally: establish the Vue and Node workspace, build the confined backend and streaming protocol, add browser-local state and IndexedDB persistence, compose the accessible ChatGPT-style interface, package it for production and Docker Compose, and finish with automated compatibility and live smoke checks. The plan preserves all existing Python workflows and keeps document chat outside the web release.

## Tasks

- [x] 1. Establish the Node, TypeScript, and Vue workspace
  - Create the root Node workspace, locked dependencies, TypeScript configurations, Vite/Vue entry points, and production/development script foundations without changing Python startup requirements.
  - Keep generated web outputs isolated under `web/dist` and configure one-shot type checking and test tooling.
  - _Requirements: 1.1, 11.5, 12.1, 12.2, 12.3, 13.9, 13.10_

  - [x] 1.1 Create the root Node/Vue project scaffolding
    - Add `package.json`, `package-lock.json`, TypeScript and Vite configuration, `web/client/index.html`, client/server source roots, and the non-shell-specific development supervisor entry point.
    - Define Node 22, Vue 3, Pinia, Vitest, Vue Test Utils, fake IndexedDB, Playwright, and axe-core dependencies and non-watch command placeholders.
    - _Requirements: 1.1, 11.5, 12.1, 12.2, 12.3, 13.9, 13.10_

  - [x] 1.2 Define shared browser-visible contracts and limits
    - Establish the initial browser-visible TypeScript surface for conversations, messages, model responses, exact chat requests, stream events, bounded errors, and fixed payload limits.
    - Keep server configuration, Ollama URLs, filesystem paths, document context, arbitrary options, and system messages out of client-visible contracts; task 2.1 performs the required behavior-preserving split of the current `web/shared/contracts.ts` into the final shared module tree.
    - _Requirements: 3.2, 8.1, 8.3, 8.4, 8.6, 8.7, 8.8, 8.12, 10.2, 14.1_

  - [ ]* 1.3 Configure one-shot web test infrastructure
    - Configure Vitest, Vue Test Utils, fake IndexedDB, Playwright, and local-only network defaults around `web-tests/unit/{server,client,shared}`, `web-tests/component/components`, `web-tests/integration/{server/routes,client}`, `web-tests/browser`, and `web-tests/smoke`.
    - Mirror server unit tests by `bootstrap`, `config`, `http`, `routes`, `security`, `static`, `ollama`, `protocol`, `validation`, and `logging`; mirror client unit tests by `stores`, `services/api`, `services/persistence`, `services/protocol`, and `accessibility`.
    - Ensure every test command exits after one run and propagates a nonzero status with the failed suite name.
    - _Requirements: 13.9, 13.10_

- [ ] 2. Implement the confined Node backend and Ollama adapter
  - Build the fixed API and static-serving backend with startup validation, content-safe logging, strict request validation, normalized model discovery, ordered NDJSON streaming, cancellation, and bounded shutdown.
  - Expose no arbitrary upstream path and persist no conversation content.
  - _Requirements: 2.1, 3.2, 3.3, 3.7, 4.2, 5.8, 8.1–8.12, 9.1, 9.4–9.8, 10.3, 10.6, 10.8, 12.7, 12.8, 14.1_

  - [ ] 2.1 Migrate partial modules into the target structure, then implement startup routing and static serving
    - Before substantive backend work, atomically split `web/server/src/http.ts` into `http/router.ts`, `http/responses.ts`, `security/headers.ts`, and `static/assets.ts`; move `server.ts` into `bootstrap/createServer.ts` and `bootstrap/shutdown.ts`; move `config.ts` into `config/index.ts`; and keep `server/src/index.ts` as the sole thin process entry.
    - In the same behavior-preserving migration, split `web/shared/contracts.ts` into browser-safe `shared/domain.ts`, `api.ts`, `protocol.ts`, and `limits.ts`, re-export through `shared/index.ts`, update all imports, and delete superseded files without temporary duplicate implementations or compatibility copies.
    - Parse and validate startup settings in `config/index.ts`; compose dependencies only in `bootstrap/createServer.ts`; dispatch fixed health, models, chat, preflight, and static requests in `http/router.ts`; keep response helpers in `http/responses.ts`, security headers in `security/headers.ts`, health behavior in `routes/health.ts`, and safe production files in `static/assets.ts`.
    - Reject unknown API paths, unsupported methods, traversal, dotfiles, directory listing, and missing builds, and apply local security headers. Preserve current behavior during moves; add new behavior only in its owning target module.
    - _Requirements: 8.1, 8.2, 9.1, 9.7, 9.8, 10.4, 12.7_

  - [~] 2.2 Implement Host, Origin, media-type, body, and schema guards
    - Implement exact Host/Origin membership and narrowly scoped CORS/preflight in `server/src/security/requestGuard.ts`, with shared security headers remaining in `security/headers.ts`; invoke guards from `http/router.ts` before body processing or route handlers.
    - Implement exact empty-body and chat parsing in `validation/emptyRequest.ts` and `validation/chatRequest.ts`, using barrel exports owned by `shared/api.ts` and `shared/limits.ts` for browser-visible contracts and limits. Incrementally enforce the byte bound, strict UTF-8 JSON, exact fields, roles, final-user rule, message count, and user code-point limit.
    - Return bounded status-specific envelopes only through `http/responses.ts`, without request content, raw values, stack traces, or secrets. Validation imports neither routes nor bootstrap, and API routing remains separate from `static/assets.ts`.
    - _Requirements: 8.3, 8.4, 8.6–8.10, 9.4, 9.5, 9.7, 10.8_

  - [~] 2.3 Implement safe model discovery and exact model authorization
    - Implement the configured HTTP client in `server/src/ollama/client.ts` and model-list parsing, de-duplication, Unicode code-point sorting, body/deadline bounds, and exact authorization in `ollama/models.ts`.
    - Implement `routes/models.ts` as a thin route depending on validation, Ollama, logging, shared contracts, and `http/responses.ts`; it must not import static serving or bootstrap. Let `routes/chat.ts` call the same fresh exact, case-sensitive model authorization before forwarding.
    - Map empty, malformed, rejected, timeout, and unavailable outcomes to stable content-free errors. Ollama modules construct only configured upstream URLs and import no client or static modules.
    - _Requirements: 2.1, 2.2, 2.6, 2.7, 8.5, 8.11, 8.12, 10.3_

  - [~] 2.4 Implement normalized NDJSON chat streaming
    - Implement fragmented UTF-8 line parsing and normalized stream-event encoding in `server/src/protocol/ndjson.ts`, using barrel exports owned by `shared/protocol.ts` and `shared/limits.ts`.
    - Implement `routes/chat.ts` as orchestration over `validation/chatRequest.ts`, `ollama/client.ts`, `ollama/models.ts`, `protocol/ndjson.ts`, `logging/safeLogger.ts`, and `http/responses.ts`; construct the sole configured `/api/chat` payload from validated ordered messages with `stream: true`.
    - Preserve nonempty delta order, enforce line/response/time bounds, and emit one start event followed by exactly one done or bounded error terminal event. Treat terminal-less EOF, malformed chunks, rejection, timeout, and overflow as defined failures. Do not import `static/assets.ts` or bootstrap modules.
    - _Requirements: 3.2, 3.3, 3.7, 8.11, 8.12, 10.3, 10.6_

  - [~] 2.5 Implement request cancellation, concurrency limits, safe logging, and graceful shutdown
    - Keep content-free structured logging in `server/src/logging/safeLogger.ts`; keep active-request registration and server composition in `bootstrap/createServer.ts`; keep signal/deadline coordination in `bootstrap/shutdown.ts`; leave `server/src/index.ts` as a thin process entry.
    - Abort each Ollama request on browser abort, response close, timeout, size failure, or shutdown; remove listeners and timers in cleanup paths. Enforce bounded concurrency without storing messages and log only safe metadata.
    - Stop accepting work on termination, abort active generations, and close sockets within the shutdown deadline. Maintain the acyclic dependency direction from entry to bootstrap to HTTP/routes and lower-level modules; no lower-level module imports bootstrap.
    - _Requirements: 4.2, 5.8, 8.11, 10.6, 12.8_

  - [ ]* 2.6 Write the property test for confined Ollama payload mapping
    - **Property 4: Accepted chat requests map to one confined Ollama payload**
    - Add `web-tests/unit/server/routes/chat.property.test.ts`; generate URL-like/options-like content around `routes/chat.ts` with stubbed `ollama/client.ts` and prove only the configured `/api/chat` payload can be sent.
    - **Validates: Requirements 3.2, 8.12, 10.3, 14.1**

  - [ ]* 2.7 Write the property test for incomplete streams
    - **Property 7: Terminal-less streams fail as incomplete**
    - Add `web-tests/unit/server/protocol/ndjson.property.test.ts`; generate valid nonterminal chunk sequences and transport fragmentations and verify EOF emits no success and produces `incomplete_stream`.
    - **Validates: Requirements 3.7**

  - [ ]* 2.8 Write the property test for strict side-effect-free validation
    - **Property 11: Strict request validation has no chat side effect**
    - Add `web-tests/unit/server/validation/chatRequest.property.test.ts` for arbitrary invalid values and `web-tests/integration/server/routes/chat-validation.test.ts` for zero Ollama chat calls after route rejection.
    - **Validates: Requirements 8.3, 8.4, 8.10**

  - [ ]* 2.9 Write the property test for independent request bounds
    - **Property 12: Independent request bounds use their specified units**
    - Add `web-tests/unit/server/validation/requestBounds.property.test.ts`; generate Unicode code points, UTF-8 body sizes, and message counts around `shared/limits.ts` boundaries and assert exact 400 or 413 behavior.
    - **Validates: Requirements 8.6, 8.7, 8.8**

  - [ ]* 2.10 Write the property test for exact model authorization
    - **Property 13: Model authorization is exact set membership**
    - Add `web-tests/unit/server/ollama/models.property.test.ts`; generate model sets and case, prefix, suffix, and normalization near-matches to prove only exact fresh membership passes.
    - **Validates: Requirements 8.5**

  - [ ]* 2.11 Write the property test for Host, Origin, and CORS decisions
    - **Property 14: Host, origin, and CORS decisions use exact same-origin membership**
    - Add `web-tests/unit/server/security/requestGuard.property.test.ts` and route-level cases in `web-tests/integration/server/routes/origin.test.ts`; verify rejected authorities never reach Ollama and CORS never returns a wildcard.
    - **Validates: Requirements 9.4, 9.5, 9.7**

  - [ ]* 2.12 Write the property test for fail-closed startup configuration
    - **Property 15: Invalid startup configuration never opens a listener**
    - Add `web-tests/unit/server/config/config.property.test.ts` for invalid settings and `web-tests/unit/server/bootstrap/createServer.test.ts` for the no-listen assertion; verify nonzero startup without secret disclosure.
    - **Validates: Requirements 9.8**

  - [ ]* 2.13 Add backend unit and protocol integration tests
    - Mirror source ownership under `web-tests/unit/server/{bootstrap,config,http,routes,security,static,ollama,protocol,validation,logging}` and put fixed-route/Ollama-stub coverage under `web-tests/integration/server/routes`.
    - Cover configuration, route/static separation, response helpers, route confinement, validation statuses, model success/empty/malformed/unavailable cases, stream fragmentation/order/completion/errors/timeouts, client abort propagation, safe logging, and bootstrap shutdown.
    - Verify the migration leaves one process entry and no superseded `http.ts`, `server.ts`, `config.ts`, or `shared/contracts.ts`; prove every rejection path avoids forbidden upstream calls.
    - _Requirements: 2.1, 2.2, 2.6, 2.7, 3.2, 3.3, 3.7, 4.2, 8.1–8.12, 9.4–9.8, 10.3, 10.6, 12.8, 13.1–13.3_

- [~] 3. Backend checkpoint
  - Ensure all tests pass, ask the user if questions arise.
  - _Requirements: 2.1, 3.2, 3.3, 3.7, 4.2, 8.1–8.12, 9.1, 9.4–9.8, 10.3, 10.6, 12.7, 12.8, 13.1–13.3_

- [ ] 4. Implement browser protocol, chat state, and IndexedDB persistence
  - Build typed same-origin API access, stream parsing, conversation transformations, generation lifecycle, retry behavior, and direct IndexedDB persistence with recovery and degraded in-memory operation.
  - Keep document data, server persistence, cookies, and localStorage out of the implementation.
  - _Requirements: 1.3–1.8, 2.2–2.7, 3.1, 3.4–3.8, 4.1, 4.3–4.8, 5.1–5.8, 10.2, 10.8, 14.1_

  - [~] 4.1 Implement versioned IndexedDB storage, queuing, and recovery
    - Implement `web/client/src/services/persistence/indexedDb.ts` as the sole IndexedDB adapter for the `teddy-web-chat` conversations, meta, and recovery stores, using barrel exports owned by `web/shared/domain.ts`.
    - Add field-by-field validation, atomic conversation/current-ID writes, ordered writes, throttled stream snapshots, immediate terminal flushes, deterministic restore, malformed-value quarantine, unsupported-version preservation, and degraded memory-only handling.
    - Keep the adapter independent of Vue components and server modules. Never render or include preserved malformed values in notices.
    - _Requirements: 5.1, 5.2, 5.6, 5.7, 5.8, 10.8_

  - [~] 4.2 Implement the same-origin backend client and stream-event parser
    - Implement relative health/models/chat transport and bounded error mapping in `web/client/src/services/api/backendClient.ts`; import request/response contracts only from the `web/shared` barrel.
    - Implement bounded NDJSON framing, exact event guards, ordered deltas, and terminal enforcement in `web/client/src/services/protocol/streamEvents.ts`, using barrel exports owned by `shared/protocol.ts` and `shared/limits.ts` without importing server protocol code.
    - Support `AbortSignal` cancellation and distinguish local stop from disconnect, malformed stream, oversized event, and terminal-less EOF. Both services remain framework-independent and import no Vue components or server modules.
    - _Requirements: 3.4–3.8, 4.1, 4.8, 10.2, 10.8_

  - [~] 4.3 Implement Pinia initialization, models, and conversation actions
    - Implement state and actions in `web/client/src/stores/chat.ts`, depending only on `services/api/backendClient.ts`, `services/persistence/indexedDb.ts`, `services/protocol/streamEvents.ts`, and browser-safe shared modules.
    - Restore or create state, load/retry models, reconcile persisted selections deterministically, create/select/clear conversations, derive local titles, and persist each valid transition.
    - Enforce exact submission gating, original-text preservation, one active generation per conversation, and browser-visible code-point limits. Keep DOM focus and rendering behavior out of the store, and do not import server modules.
    - _Requirements: 1.5, 1.7, 1.8, 2.2–2.7, 5.1–5.7_

  - [~] 4.4 Implement streaming generation, stop, retry, and context construction
    - Extend `web/client/src/stores/chat.ts` for generation orchestration and keep wire parsing and network I/O in `services/protocol/streamEvents.ts` and `services/api/backendClient.ts` respectively.
    - Append adjacent user/assistant records before requesting, update the addressed conversation during navigation, persist through `services/persistence/indexedDb.ts`, and finalize complete/failed/interrupted states.
    - Abort only the targeted generation, retain empty or partial interrupted responses, rebuild retry context through the associated user message, and replace failed/interrupted assistants without duplicate users. Exclude invalid assistant states and all document/system/options fields from outgoing messages shaped by barrel exports owned in `shared/api.ts`.
    - _Requirements: 3.1, 3.4–3.8, 4.1, 4.3–4.8, 14.1_

  - [ ]* 4.5 Write the property test for exact submission gating
    - **Property 1: Submission gating is exact and duplicate-safe**
    - Add `web-tests/unit/client/stores/submission.property.test.ts`; generate composer text, installed/selected model states, and active-generation states around `stores/chat.ts` and verify request/user-message counts.
    - **Validates: Requirements 1.5, 1.7, 1.8, 2.5, 2.6**

  - [ ]* 4.6 Write the property test for deterministic model reconciliation
    - **Property 2: Model presentation and reconciliation are deterministic**
    - Add `web-tests/unit/client/stores/modelReconciliation.property.test.ts`; generate response order, duplicates, and persisted selections and verify fixed sorting and exact membership restoration.
    - **Validates: Requirements 2.2, 2.4, 2.5**

  - [ ]* 4.7 Write the property test for conversation-scoped model selection
    - **Property 3: Model selection changes only the active conversation**
    - Add `web-tests/unit/client/stores/modelSelection.property.test.ts`; generate valid collections and selections and prove every non-active conversation remains unchanged.
    - **Validates: Requirements 2.3, 5.5**

  - [ ]* 4.8 Write the property test for recoverable non-success terminal states
    - **Property 6: Every non-successful generation preserves recoverable state**
    - Add `web-tests/unit/client/stores/generationTerminal.property.test.ts`; generate content prefixes and terminal causes and verify status, exact retained content, and cleared active-generation state.
    - **Validates: Requirements 3.8, 4.3, 4.4, 4.7, 4.8**

  - [ ]* 4.9 Write the property test for retry replacement
    - **Property 8: Retry replaces one assistant without duplicating its user**
    - Add `web-tests/unit/client/stores/retry.property.test.ts`; generate failed/interrupted histories and verify exact context, current model use, one user record, and one replacement assistant.
    - **Validates: Requirements 4.5, 4.6, 4.7**

  - [ ]* 4.10 Write the property test for IndexedDB round trips
    - **Property 9: IndexedDB persistence round-trips valid chat state**
    - Add `web-tests/unit/client/services/persistence/indexedDb.property.test.ts`; generate valid `shared/domain.ts` records, commit through the serialized queue, reopen, and compare semantic state and message order.
    - **Validates: Requirements 5.1, 5.2**

  - [ ]* 4.11 Write the property test for conversation collection transformations
    - **Property 10: Conversation actions preserve collection invariants**
    - Add `web-tests/unit/client/stores/conversationActions.property.test.ts`; generate collections and apply new, confirmed clear, and select actions while checking only intended records and the current ID change.
    - **Validates: Requirements 5.3, 5.4, 5.5**

  - [ ]* 4.12 Write the property test for end-to-end ordered streaming
    - **Property 5: Streaming is an ordered projection**
    - Add `web-tests/integration/client/orderedStreaming.property.test.ts`; generate Ollama chunks and UTF-8 fragmentation through the server `protocol/ndjson.ts` boundary and client `services/protocol/streamEvents.ts`, then compare completed content to ordered source concatenation.
    - **Validates: Requirements 3.3, 3.4, 3.6**

  - [ ]* 4.13 Add client state, persistence, and protocol unit tests
    - Mirror ownership under `web-tests/unit/client/stores`, `services/api`, `services/persistence`, `services/protocol`, and `accessibility`; put multi-module service/store cases under `web-tests/integration/client`.
    - Cover Unicode validity/title derivation, context construction, model states, conversation ordering/actions, stream terminal classification, retry, abort, IndexedDB restoration/quarantine, and rejected-write degradation.
    - Assert recovery and network errors omit message, title, and stored-value content, and add an import-boundary check proving client and shared modules do not resolve server modules.
    - _Requirements: 1.5, 1.7, 1.8, 2.2–2.7, 3.1, 3.4–3.8, 4.1, 4.3–4.8, 5.1–5.7, 10.8, 13.4_

- [ ] 5. Build the accessible ChatGPT-style Vue interface
  - Compose semantic, responsive components around store actions and state while preserving keyboard operation, focus behavior, textual statuses, and user-controlled transcript scrolling.
  - Bundle all visual resources locally and provide no document attachment, indexing, retrieval, or document-chat controls.
  - _Requirements: 1.2–1.8, 2.2–2.7, 3.4–3.6, 4.1, 4.3–4.8, 5.3–5.7, 6.1–6.7, 7.1–7.10, 10.4, 14.1, 14.3_

  - [~] 5.1 Implement the application shell and responsive conversation navigation
    - Move the current root component to `web/client/src/app/App.vue` when composing `components/AppShell.vue`; update imports atomically and leave no duplicate `client/src/App.vue`.
    - Implement the skip link and active-chat landmarks in `components/AppShell.vue`, and the sorted desktop list plus below-768-pixel modal drawer in `components/ConversationSidebar.vue`. Components consume typed store state/actions and import neither browser service implementations nor server modules.
    - Implement drawer focus entry/return and post-creation composer focus through `accessibility/focus.ts`, with component refs passed explicitly rather than stored in Pinia.
    - _Requirements: 1.2, 5.3, 5.5, 6.1–6.4, 7.2, 7.5–7.7_

  - [~] 5.2 Implement model selection, transcript, messages, and announcements
    - Implement installed/empty/missing/error model states and retry guidance in `components/ModelSelect.vue`; invoke only typed actions from `stores/chat.ts`.
    - Implement chronological output and follow-latest behavior in `components/MessageTranscript.vue`, role/status text in `components/MessageEntry.vue`, and stable polite/alert regions in `components/StatusAnnouncement.vue`.
    - Keep bottom detection and DOM scrolling inside transcript components, use shared domain types through the browser-safe barrel, and do not import `services/api` or server modules from presentation components.
    - _Requirements: 1.3, 2.2–2.7, 3.4–3.6, 6.5, 6.6, 7.2–7.4, 7.10_

  - [~] 5.3 Implement the composer, stop/retry controls, confirmation dialog, and notices
    - Implement IME-safe Enter, Shift+Enter, disabled reasons, submit/Stop replacement, and retry controls in `components/ChatComposer.vue`, calling `stores/chat.ts` actions rather than browser services directly.
    - Implement focus containment, Escape dismissal, and restoration in `components/ConfirmDialog.vue` with helpers from `accessibility/focus.ts`; render content-free recovery/persistence notices in `components/RecoveryNotice.vue`.
    - Compose clear confirmation and the general-chat-only document-unavailable notice in `app/App.vue`. Do not add document services, server imports, or a second state owner.
    - _Requirements: 1.4–1.8, 4.1, 4.3–4.8, 5.4, 5.6, 5.7, 7.2–7.4, 7.8–7.10, 10.8, 14.1, 14.3_

  - [~] 5.4 Implement local styling, viewport behavior, and focus presentation
    - Define design tokens, focus treatment, local/system font policy, and reduced-motion behavior in `web/client/src/styles/tokens.css`; define the shell, sidebar, transcript, messages, composer, dialogs, wrapping, safe areas, targets, and breakpoints in `styles/app.css`.
    - Import styles once from `client/src/main.ts`; components use classes and semantic state without embedding remote assets or duplicating global style ownership.
    - Prevent page-level horizontal scrolling and keep controls operable at 320, 767, 768, and 1280 CSS-pixel widths with non-color status cues and visible focus.
    - _Requirements: 6.1–6.4, 6.7, 7.1, 7.9, 7.10, 10.4_

  - [ ]* 5.5 Add Vue component and automated accessibility tests
    - Mirror each Vue component under `web-tests/component/components`, including `AppShell`, `ConversationSidebar`, `ModelSelect`, `MessageTranscript`, `MessageEntry`, `ChatComposer`, `StatusAnnouncement`, `ConfirmDialog`, and `RecoveryNotice` test files.
    - Test idle/loading/empty/generating/interrupted/failed/recovery/mobile/desktop/dialog states, landmarks, names, status text, Enter/Shift+Enter/IME behavior, stop/retry, duplicate-submit blocking, and store-action wiring with services mocked below the store boundary.
    - Verify live announcements do not move focus, drawer/dialog/new-conversation focus flows work, focus indicators and non-color meanings exist, and axe reports no serious or critical violations.
    - _Requirements: 1.2–1.8, 2.6, 2.7, 4.1, 4.3–4.8, 7.1–7.10, 13.5_

  - [ ]* 5.6 Add browser workflow, responsive, and accessibility integration tests
    - Put compiled real-browser workflows under `web-tests/browser`; keep component tests out of this suite and use only the public page/API boundary.
    - Exercise production UI workflows at 320, 767, 768, and 1280 CSS pixels, checking drawer breakpoints, no horizontal overflow, keyboard-only operation, dialogs, visible focus, and live regions.
    - Verify conversation create/switch/clear/reload, selected-model restoration, malformed persistence recovery, persistence failure, follow-latest behavior, stop before/after content, retry, model retry, and connection loss. Run axe and deny external network access while recording that browser requests stay on the page origin.
    - _Requirements: 3.8, 4.3–4.8, 5.2–5.7, 6.2–6.6, 7.1–7.10, 10.1, 10.2, 13.4–13.7_

- [~] 6. Browser feature checkpoint
  - Ensure all tests pass, ask the user if questions arise.
  - _Requirements: 1.1–1.8, 2.1–2.7, 3.1–3.8, 4.1–4.8, 5.1–5.8, 6.1–6.7, 7.1–7.10, 10.1–10.8, 13.1–13.7, 14.1, 14.3_

- [ ] 7. Wire production assets, privacy controls, and general-chat scope
  - Connect the Vue application, backend, production build, and fixed runtime assets into one same-origin service with fail-closed startup and no external runtime behavior.
  - Keep all document-chat implementation and data paths outside the web bundle and backend.
  - _Requirements: 8.2, 10.1–10.8, 12.3, 12.4, 12.6, 12.7, 14.1, 14.3, 14.4_

  - [~] 7.1 Wire the application entry point and production build pipeline
    - Keep `web/client/src/main.ts` as the sole browser entry: initialize Pinia, import `app/App.vue` and `styles/{tokens,app}.css`, and invoke the chat-store initialization without duplicating state or service logic.
    - Compile the server from the sole thin `web/server/src/index.ts` entry and its acyclic module graph. Produce only fingerprinted client assets in `web/dist/public` and compiled Node ESM in `web/dist/server`.
    - Update `web/scripts/clean.mjs`, Vite, and TypeScript build inputs for the target tree; clear generated output before building and fail on type, bundle, server, import-boundary, circular-dependency, or external-runtime-reference errors. Production start validates both outputs before listening.
    - _Requirements: 1.1, 6.7, 10.1, 10.4, 12.3, 12.4, 12.6, 12.7_

  - [~] 7.2 Enforce production privacy and release-scope boundaries
    - Configure same-origin runtime requests, restrictive CSP/security headers, zero telemetry/update/remote logging integrations, and content-free user and server errors.
    - Verify the web code has no document attachment, indexing, retrieval, document volume, Python output, or arbitrary Ollama option path; leave `doc_chat.py` untouched and available.
    - _Requirements: 10.2–10.8, 11.6, 11.8, 14.1, 14.3, 14.4_

  - [ ]* 7.3 Write the property test for content-safe errors and logs
    - **Property 16: Errors and logs do not disclose local content**
    - Add server sentinel cases under `web-tests/unit/server/logging/safeLogger.property.test.ts` and client notice cases under `web-tests/integration/client/contentRedaction.property.test.ts`; inspect API/stream errors, notices, and logs without crossing source dependency boundaries.
    - **Validates: Requirements 8.11, 10.6, 10.8**

  - [ ]* 7.4 Add production build, static-route, privacy, and shutdown tests
    - Put static path/header tests under `web-tests/unit/server/static` and `web-tests/unit/server/security`, route/static separation and shutdown integration under `web-tests/integration/server/routes`, and compiled production/privacy checks under `web-tests/smoke`.
    - Recursively inspect production HTML/CSS/JavaScript/manifests for external runtime URLs; verify CSP, fixed routes, traversal rejection, missing-build failure, one process entry, acyclic boundaries, and no telemetry dependency.
    - Serve the build against local stubs with external networking denied, verify model discovery and streaming, and test `bootstrap/shutdown.ts` with active streams against the shutdown deadline.
    - _Requirements: 8.2, 10.1–10.8, 12.6–12.8, 13.7_

- [ ] 8. Add the isolated multi-stage web image and Compose service
  - Package only production web artifacts in a non-root, read-only runtime image and add the web service without replacing or sharing storage with existing Ollama and Python services.
  - Publish only on host loopback and use the private Compose network for Ollama.
  - _Requirements: 9.2, 9.3, 9.6, 11.1–11.8, 12.5_

  - [~] 8.1 Create the multi-stage web Docker image and build exclusions
    - Add `Dockerfile.web` with a pinned Node 22 Alpine build stage, locked install, one-shot production build, minimal runtime stage, non-root user, and no source/development dependencies.
    - Update `.dockerignore` to exclude repository metadata, specs, dependencies, caches, tests' temporary data, outputs, documents, indexes, and local model data from layers.
    - _Requirements: 10.1, 10.4, 10.7, 11.5, 11.6, 12.3, 12.6_

  - [~] 8.2 Integrate the web service into Compose without changing existing workflows
    - Add the health-gated `web` service, container-only wildcard listen, exact public Hosts/Origins, `http://ollama:11434`, loopback-only port publication, read-only root, tmpfs, and Node-based health check.
    - Preserve existing `ollama`, `init`, and `cli` definitions, profiles, health checks, named volumes, bind mounts, stdin/TTY behavior, Modelfile, prompts, Python sources, and non-volume-deleting stop behavior.
    - Do not mount documents, outputs, document index, model storage, source code, or Docker socket into the web container.
    - _Requirements: 9.2, 9.3, 9.6, 11.1–11.8, 12.5, 14.4_

  - [ ]* 8.3 Add Docker configuration, isolation, retention, and readiness tests
    - Assert Compose retains all existing services/volumes/mounts, publishes web only on `127.0.0.1`, uses internal Ollama addressing, and waits for Ollama health.
    - Build/start/inspect/stop the web image non-interactively, verify health and a local stream, preserve seeded model/document-index volumes across `down`, and prove browser activity does not alter outputs, documents, or document-index data.
    - _Requirements: 9.2, 9.3, 9.6, 11.1–11.8, 12.5, 13.8_

- [ ] 9. Complete aggregate automation and Python compatibility coverage
  - Provide one-shot orchestration for all web checks and existing Python regressions, with explicit suite failures and a dedicated live local smoke harness.
  - Preserve host and Docker Python commands independently of Node dependency availability.
  - _Requirements: 11.3–11.7, 12.1–12.5, 13.9, 13.10, 14.4_

  - [~] 9.1 Finalize root non-watch build, start, and test orchestration
    - Complete root scripts for deterministic install, development, production build/start, type checking, unit/property/component/accessibility/backend/browser/privacy/Docker suites, and aggregate failure propagation.
    - Keep development/start as documented long-running operator commands while automation uses only one-shot invocations such as `vitest --run` and non-interactive Playwright reporting.
    - _Requirements: 12.1–12.5, 13.9, 13.10_

  - [ ]* 9.2 Add existing Python regression and command-compatibility checks
    - Invoke `python -m unittest discover -s tests -p "test_*.py"` from the aggregate non-watch suite and verify it runs when `node_modules` is absent.
    - Add non-destructive checks for existing host entry points and representative Docker `init`/`cli` workflows, including current `doc_chat.py` access, stdin/TTY, model selection, index, docs, and outputs behavior.
    - _Requirements: 11.3–11.7, 13.9, 13.10, 14.4_

  - [ ]* 9.3 Add full-stack local integration coverage
    - Start the compiled backend against a local Ollama stub from the test harness and exercise model success/empty/failure, ordered streaming, stop, retry, connection loss, persistence, and bounded shutdown through the browser client.
    - Assert browser networking remains same-origin, backend networking remains Ollama-only, failures are content-free, and every process is cleaned up by the harness.
    - _Requirements: 2.1–2.7, 3.1–3.8, 4.1–4.8, 5.1–5.8, 10.1–10.8, 13.1–13.7_

  - [ ]* 9.4 Create the live local smoke-test harness
    - Add a bounded, non-interactive script that builds production assets, starts the compiled server against an available local Ollama service or controlled local stub, waits for health, discovers models, completes one streamed general-chat response, and terminates all child processes.
    - Fail with a named step and nonzero exit on startup, health, model, stream, privacy/network, or cleanup errors; do not exercise document chat.
    - _Requirements: 3.1–3.7, 10.1–10.5, 12.3, 12.4, 12.8, 13.10, 14.1_

- [~] 10. Update operator documentation for web chat
  - Document Project Root commands for deterministic installation, development, build, production start, aggregate tests, and Docker build/start/inspect/log/stop without volume deletion.
  - State localhost-only exposure, browser IndexedDB storage, offline/privacy behavior, required local Ollama models, error recovery, and how to run long-lived commands manually.
  - Identify document chat as a follow-up for the web interface and retain the existing Python `doc_chat.py` instructions without adding document-chat web behavior.
  - _Requirements: 9.1–9.3, 10.1, 10.7, 11.3–11.8, 12.1–12.5, 14.2, 14.4_

- [~] 11. Live smoke-test checkpoint
  - Run the bounded live local smoke harness, the aggregate non-watch web suite, and Python regression checks; ensure all tests pass, ask the user if questions arise.
  - Confirm the smoke path performs only general chat, uses localhost/local Compose networking, and leaves existing Python files, outputs, documents, indexes, and persistent volumes intact.
  - _Requirements: 3.1–3.7, 9.1–9.6, 10.1–10.8, 11.1–11.8, 12.1–12.8, 13.1–13.10, 14.1, 14.4_

## Notes

- Tasks marked with `*` are optional test tasks and can be skipped for a faster implementation pass; core implementation tasks are not optional.
- Every correctness property from the design has its own property-test task and requirement traceability.
- All automated commands must be non-watch and return a nonzero status on failure.
- Document attachment, indexing, retrieval, citations, and document-grounded web chat are intentionally excluded. The existing Python `doc_chat.py` workflow remains available.
- Long-running development or production services should be started manually by the operator; automated test and smoke harnesses must be bounded and clean up their processes.

## Task Dependency Graph

```json
{
  "waves": [
    { "id": 0, "tasks": ["1.1"] },
    { "id": 1, "tasks": ["1.2"] },
    { "id": 2, "tasks": ["1.3"] },
    { "id": 3, "tasks": ["2.1"] },
    { "id": 4, "tasks": ["2.2"] },
    { "id": 5, "tasks": ["2.3"] },
    { "id": 6, "tasks": ["2.4"] },
    { "id": 7, "tasks": ["2.5"] },
    { "id": 8, "tasks": ["2.6", "2.7", "2.8", "2.9", "2.10", "2.11", "2.12"] },
    { "id": 9, "tasks": ["2.13"] },
    { "id": 10, "tasks": ["3"] },
    { "id": 11, "tasks": ["4.1", "4.2"] },
    { "id": 12, "tasks": ["4.3"] },
    { "id": 13, "tasks": ["4.4"] },
    { "id": 14, "tasks": ["4.5", "4.6", "4.7", "4.8", "4.9", "4.10", "4.11", "4.12"] },
    { "id": 15, "tasks": ["4.13"] },
    { "id": 16, "tasks": ["5.1"] },
    { "id": 17, "tasks": ["5.2", "5.3"] },
    { "id": 18, "tasks": ["5.4"] },
    { "id": 19, "tasks": ["5.5", "5.6"] },
    { "id": 20, "tasks": ["6"] },
    { "id": 21, "tasks": ["7.1"] },
    { "id": 22, "tasks": ["7.2"] },
    { "id": 23, "tasks": ["7.3", "7.4"] },
    { "id": 24, "tasks": ["8.1"] },
    { "id": 25, "tasks": ["8.2"] },
    { "id": 26, "tasks": ["8.3"] },
    { "id": 27, "tasks": ["9.1"] },
    { "id": 28, "tasks": ["9.2", "9.3", "9.4"] },
    { "id": 29, "tasks": ["10"] },
    { "id": 30, "tasks": ["11"] }
  ]
}
```
