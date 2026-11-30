# Design Document: Web Chat UI

## Overview

The feature adds a Vue 3 browser client and a narrow Node.js backend to Teddy Local AI. The browser communicates only with the backend on its own origin. The backend serves the compiled client, validates a small fixed API, and communicates only with the configured local Ollama API. Conversations remain in IndexedDB in the browser; the backend does not write prompts, responses, or conversation records to disk.

The web feature is additive. Existing Python host commands, the current Python Docker image, Ollama model storage, document index storage, document bind mounts, output bind mounts, prompts, and model initialization behavior remain unchanged. A separate multi-stage web image is added to Compose. Document chat remains available through `doc_chat.py` but is not exposed through the web client or backend.

The implementation language is TypeScript for both the Vue client and Node backend. The backend uses Node's built-in HTTP server and `fetch`/Web Streams APIs instead of a general proxy framework. This keeps the route surface explicit and prevents accidental forwarding of arbitrary Ollama paths.

### Goals

- Provide an accessible, responsive general-chat interface built with Vue 3.
- Persist browser conversations in IndexedDB without server-side conversation storage.
- Stream ordered Ollama output through a bounded newline-delimited JSON protocol.
- Validate request schema, model membership, host, origin, body size, message size, and message count before forwarding.
- Bind Host Mode to loopback and publish Docker Mode only on host loopback.
- Build all runtime assets locally and perform no telemetry or external runtime fetches.
- Preserve every current Python and Docker workflow.
- Supply non-watch unit, component, integration, accessibility, smoke, and Python regression checks.

### Non-Goals

- Document attachment, indexing, retrieval, citations, or document-grounded chat.
- Importing or exporting conversations to `outputs` or the Python CLI.
- User accounts, authentication, cloud synchronization, remote access, or multi-user operation.
- Markdown extensions that fetch remote resources. The first release renders assistant content as safe text with local formatting only.
- Arbitrary Ollama API access, model pulling, model creation, model deletion, or Ollama configuration from the browser.
- Replacing `chat.py`, `ask.py`, `doc_chat.py`, `init_models.py`, or `ollama_client.py`.

## Architecture

```mermaid
flowchart LR
    Browser[Browser\nVue production build]
    IDB[(IndexedDB\nteddy-web-chat)]

    subgraph WebProcess[Node web process]
        Static[Static asset server]
        Guard[Host and Origin guard]
        Routes[Fixed API routes]
        OllamaAdapter[Ollama adapter]
    end

    Ollama[Ollama API]
    Py[Existing Python CLI services]
    PyData[(outputs / document-index)]

    Browser <-->|same-origin HTTP + NDJSON| Guard
    Browser <--> IDB
    Guard --> Static
    Guard --> Routes
    Routes --> OllamaAdapter
    OllamaAdapter <-->|/api/tags and /api/chat only| Ollama
    Py <-->|existing API calls| Ollama
    Py <--> PyData
```

The trust boundaries are:

1. The browser/Node boundary. Every API request is untrusted even though the service is local.
2. The Node/Ollama boundary. Ollama responses are bounded and schema-validated before being sent to the browser.
3. The host/container boundary. Compose publishes the web port only on `127.0.0.1`; container-to-container Ollama traffic stays on the private Compose network.
4. The browser persistence boundary. IndexedDB values are treated as untrusted and validated on every load.

### Request Flow

1. The browser loads bundled HTML, CSS, JavaScript, icons, and fonts from the Node origin.
2. The Vue application opens IndexedDB and restores valid conversation state or creates an in-memory recovery conversation.
3. The browser calls `POST /api/models` with a same-origin request. The backend validates `Host`, `Origin`, media type, body size, and the exact empty-object schema before requesting `/api/tags` from Ollama.
4. On submit, the client appends and persists a user message and a streaming assistant placeholder before calling `POST /api/chat`.
5. The backend validates the complete request and retrieves a fresh installed-model set. It sends only `{model, messages, stream: true}` to the configured `/api/chat` endpoint.
6. The backend parses Ollama's JSON-lines stream and emits an application-owned NDJSON protocol. It preserves delta order and emits exactly one terminal `done` or `error` event.
7. The client incrementally updates the assistant record, status announcement, scrolling behavior, and IndexedDB snapshot.
8. Client cancellation or disconnect aborts the upstream Ollama request. Process shutdown aborts every remaining upstream request within the shutdown deadline.

## Project Structure

The target layout is shallow, area-based, and additive. Root tooling and configuration stay at the Project Root. Existing Python, PowerShell, and batch entry points stay in their current locations so host and Docker workflows retain their command paths.

```text
C:\App\LoAI\
├── package.json
├── package-lock.json
├── tsconfig.json
├── tsconfig.client.json
├── tsconfig.server.json
├── vite.config.ts
├── Dockerfile                 # existing Python image; remains in place
├── Dockerfile.web             # web image; additive
├── compose.yaml
├── .dockerignore
├── .gitignore
├── README.md
├── LOCAL-AI-OFFLINE-SETUP.md
├── Modelfile
├── ask.py                     # existing entry point; remains in place
├── chat.py                    # existing entry point; remains in place
├── doc_chat.py                # existing entry point; remains in place
├── init_models.py             # existing entry point; remains in place
├── ollama_client.py
├── runtime_config.py
├── SETUP.ps1                  # existing entry point; remains in place
├── build-my-model.ps1         # existing entry point; remains in place
├── build-my-model.bat         # existing entry point; remains in place
├── START-ASK.bat              # existing entry point; remains in place
├── START-CHAT.bat             # existing entry point; remains in place
├── prompts\
├── docs_to_chat\
├── outputs\
├── tests\                     # existing Python suites remain in place
├── web\
│   ├── client\
│   │   ├── index.html
│   │   └── src\
│   │       ├── main.ts
│   │       ├── app\
│   │       │   └── App.vue
│   │       ├── components\
│   │       │   ├── AppShell.vue
│   │       │   ├── ConversationSidebar.vue
│   │       │   ├── ModelSelect.vue
│   │       │   ├── MessageTranscript.vue
│   │       │   ├── MessageEntry.vue
│   │       │   ├── ChatComposer.vue
│   │       │   ├── StatusAnnouncement.vue
│   │       │   ├── ConfirmDialog.vue
│   │       │   └── RecoveryNotice.vue
│   │       ├── stores\
│   │       │   └── chat.ts
│   │       ├── services\
│   │       │   ├── api\
│   │       │   │   └── backendClient.ts
│   │       │   ├── persistence\
│   │       │   │   └── indexedDb.ts
│   │       │   └── protocol\
│   │       │       └── streamEvents.ts
│   │       ├── accessibility\
│   │       │   └── focus.ts
│   │       └── styles\
│   │           ├── tokens.css
│   │           └── app.css
│   ├── server\
│   │   └── src\
│   │       ├── index.ts       # sole thin process entry
│   │       ├── bootstrap\
│   │       │   ├── createServer.ts
│   │       │   └── shutdown.ts
│   │       ├── config\
│   │       │   └── index.ts
│   │       ├── http\
│   │       │   ├── router.ts
│   │       │   └── responses.ts
│   │       ├── routes\
│   │       │   ├── health.ts
│   │       │   ├── models.ts
│   │       │   └── chat.ts
│   │       ├── security\
│   │       │   ├── headers.ts
│   │       │   └── requestGuard.ts
│   │       ├── static\
│   │       │   └── assets.ts
│   │       ├── ollama\
│   │       │   ├── client.ts
│   │       │   └── models.ts
│   │       ├── protocol\
│   │       │   └── ndjson.ts
│   │       ├── validation\
│   │       │   ├── emptyRequest.ts
│   │       │   └── chatRequest.ts
│   │       └── logging\
│   │           └── safeLogger.ts
│   ├── shared\
│   │   ├── domain.ts
│   │   ├── api.ts
│   │   ├── protocol.ts
│   │   ├── limits.ts
│   │   └── index.ts           # browser-safe barrel
│   └── scripts\
│       ├── clean.mjs
│       └── dev.mjs
└── web-tests\
    ├── unit\
    │   ├── server\
    │   │   ├── bootstrap\
    │   │   ├── config\
    │   │   ├── http\
    │   │   ├── routes\
    │   │   ├── security\
    │   │   ├── static\
    │   │   ├── ollama\
    │   │   ├── protocol\
    │   │   ├── validation\
    │   │   └── logging\
    │   ├── client\
    │   │   ├── stores\
    │   │   ├── services\api\
    │   │   ├── services\persistence\
    │   │   ├── services\protocol\
    │   │   └── accessibility\
    │   └── shared\
    ├── component\components\
    ├── integration\
    │   ├── server\routes\
    │   └── client\
    ├── browser\
    └── smoke\
```

The tree is exact for feature-owned source areas. A directory receives another file only when the design or an implementation task names that file. Generated output remains limited to `web/dist/public` and `web/dist/server`; generated files are not source modules.

### Import and Dependency Boundaries

- `web/client` may import Vue/Pinia dependencies and browser-safe exports from `web/shared`. Client modules never import `web/server`, Node built-ins, server configuration, filesystem paths, or the Ollama base URL.
- `web/shared/domain.ts`, `api.ts`, `protocol.ts`, and `limits.ts` contain browser-safe types, pure constants, and pure guards only. `web/shared/index.ts` is their barrel, and client/server runtime modules consume shared exports through that barrel. Shared modules import neither client nor server runtime modules and have no Node, Vue, DOM, storage, network, process, or filesystem side effects.
- `web/server/src/routes` may depend on `validation`, `ollama`, `protocol`, `logging`, shared contracts, and HTTP response helpers. Route modules do not import `static/assets.ts`, process/bootstrap modules, or client code.
- `web/server/src/static/assets.ts` owns static path resolution and file responses. `http/router.ts` dispatches either fixed API routes or static handling, but static serving and API route implementation remain separate modules.
- `bootstrap/createServer.ts` is the composition root for configuration, route handlers, the HTTP router, active-request state, and the Node server. `bootstrap/shutdown.ts` owns termination coordination. `server/src/index.ts` remains the sole thin process entry and contains no request, validation, static, or Ollama behavior.
- Lower-level modules do not import bootstrap modules. The dependency direction is entry → bootstrap → HTTP/routes/static → validation/Ollama/protocol/logging/shared. Imports must form an acyclic graph; no circular imports are permitted.
- Client presentation components depend on `stores/chat.ts` and browser services through typed actions. `stores/chat.ts` may depend on `services/api`, `services/persistence`, `services/protocol`, and shared modules. Browser services do not import Vue components.
- Tests live under the suite that matches their scope and mirror the relevant source area. Pure module tests use `web-tests/unit`; Vue rendering tests use `component/components`; route-to-stub and client-service integration use `integration`; real browser workflows use `browser`; production, privacy, and Docker checks use `smoke`.

### Behavior-Preserving Migration Map

The partial implementation is reorganized before substantive backend work continues:

| Current file | Target module or modules | Migration rule |
|---|---|---|
| `web/server/src/http.ts` | `http/router.ts`, `http/responses.ts`, `security/headers.ts`, `static/assets.ts` | Move dispatch, JSON/error responses, security headers, and static asset behavior into their single owners. Preserve route/status/header/path behavior while moving it. |
| `web/server/src/server.ts` | `bootstrap/createServer.ts` and `bootstrap/shutdown.ts` | Isolate server construction and shutdown wiring from request behavior. |
| `web/server/src/index.ts` | `web/server/src/index.ts` | Keep one root process entry. It parses startup state through bootstrap, reports bounded startup errors, and contains no implementation logic. Do not create a second executable entry under `bootstrap`. |
| `web/server/src/config.ts` | `config/index.ts` | Move configuration parsing and exported configuration types without changing defaults or validation behavior. |
| `web/shared/contracts.ts` | `shared/domain.ts`, `shared/api.ts`, `shared/protocol.ts`, `shared/limits.ts`, `shared/index.ts` | Split domain records, HTTP contracts, stream contracts, and limits; re-export the public surface from the browser-safe barrel and update imports atomically. |
| `web/client/src/App.vue` | `web/client/src/app/App.vue` | Move the root component and update `main.ts` in the same change. |

Each migration is completed atomically: move behavior to its target owner, update all imports and tests, and remove the superseded file in the same task. The implementation must not create temporary compatibility copies, parallel routers, duplicate constants, duplicate contract definitions, or two process entries. Reorganization preserves observable behavior; functional changes are made only in the later task that owns that behavior.

The root `package.json` continues to own all web commands so operators run them from the Project Root. Server and client share only the browser-safe `web/shared` surface. Existing root tooling, Python modules, PowerShell scripts, batch files, prompts, document paths, outputs, and Docker workflow paths remain where they are.

## Components and Interfaces

The system is divided into a Vue presentation layer, a browser state/persistence layer, a fixed Node HTTP interface, and an Ollama adapter. The Vue components invoke typed store actions rather than networking directly. The store uses `backendClient` for the three browser API operations and `indexedDb` for local persistence. On the server, the request guard runs before fixed route handlers; only the model and chat handlers can invoke the Ollama adapter. Shared contracts define browser-visible request and stream shapes without exposing server configuration.

## Vue Application Design

### Component Responsibilities

| Component | Responsibility |
|---|---|
| `AppShell` | Defines desktop grid, mobile drawer, active chat region, skip link, and global notices. |
| `ConversationSidebar` | Lists conversations by `updatedAt`, exposes new/select actions, and implements the mobile navigation drawer. |
| `ModelSelect` | Displays deterministic model options and missing/empty/discovery-error states. |
| `MessageTranscript` | Renders chronological messages, owns bottom-position detection, and exposes “Jump to latest.” |
| `MessageEntry` | Renders role, textual content, and textual status (`Generating`, `Interrupted`, `Failed`) without color-only meaning. |
| `ChatComposer` | Owns draft text, keyboard submission, multiline behavior, submit/stop replacement, and disabled explanations. |
| `StatusAnnouncement` | Provides persistent visible status text and a polite/alert live-region strategy. |
| `ConfirmDialog` | Confirms destructive clearing, traps focus, supports Escape, and restores focus. |
| `RecoveryNotice` | Reports IndexedDB recovery or persistence failures without displaying stored content. |

Components receive state and callbacks; conversation, request, and persistence rules stay in the chat store and service modules. This prevents responsive rendering changes from changing message logic.

### Application State

A Pinia store named `useChatStore` owns serializable state and transient runtime state:

```ts
interface ChatState {
  conversations: Record<string, Conversation>;
  conversationOrder: string[];
  currentConversationId: string;
  models: string[];
  modelLoad: {
    status: "idle" | "loading" | "ready" | "empty" | "failed";
    message?: string;
  };
  composerDrafts: Record<string, string>;
  activeGenerations: Record<string, ActiveGeneration>;
  persistence: {
    status: "opening" | "ready" | "degraded";
    message?: string;
  };
  recoveryNotice?: string;
}

interface ActiveGeneration {
  conversationId: string;
  userMessageId: string;
  assistantMessageId: string;
  requestId: string;
  abortController: AbortController;
  receivedContent: boolean;
  startedAt: number;
}
```

`AbortController`, request readers, DOM references, and timers are runtime-only and are excluded from IndexedDB. The implementation permits at most one active generation per conversation. The backend also applies a small process-wide concurrency bound, returning `429` before contacting Ollama when the configured maximum is reached. Switching conversations does not reassign an active request; incoming deltas continue to update the conversation identified by `conversationId`. The sidebar marks conversations that are generating. The active conversation exposes its own Stop action.

### Store Actions and Invariants

- `initialize()` opens IndexedDB, restores state, creates a conversation when necessary, and then loads models.
- `loadModels()` replaces the model list only after complete response validation. It sorts with a fixed Unicode code-point comparator, not locale-sensitive browser collation.
- `selectModel(model)` accepts only a current installed model and persists it on the current conversation.
- `newConversation()` creates a UUID-based empty conversation, retains existing conversations, selects it, persists it, closes mobile navigation, and focuses the composer after Vue renders.
- `clearConversation()` runs only after dialog confirmation, refuses to clear while that conversation is generating, empties its messages, updates its timestamp, and commits the transaction.
- `submit()` trims only for the validity decision. It preserves the user's original text, creates adjacent user and streaming-assistant records, persists them, then starts the request. A second submit for that conversation is a no-op while its generation entry exists.
- `stop(conversationId)` aborts only that conversation's controller. The assistant record becomes `interrupted`, including when its content is empty.
- `retry(assistantMessageId)` requires a failed or interrupted assistant record. It replaces that record in place with a new streaming assistant ID, keeps the associated user message exactly once, and submits reconstructed context with the currently selected model.
- `selectConversation(id)` changes the active ID only if the conversation exists and restores that conversation's selected model state.

Submission is enabled only when all conditions hold: composer content has at least one non-whitespace code point, an installed model is selected, model discovery is ready, the conversation has no active generation, and the user message is within the client-visible 32,000-code-point bound. The backend remains authoritative for every limit.

### Context Construction

For a normal submission, the request contains messages in stored order through the newly appended user message. Completed assistant messages and user messages are included. Failed, interrupted, or streaming assistant messages are excluded because they are not accepted conversation turns. For retry, context ends at the original associated user message; the failed/interrupted assistant being replaced is excluded. This produces the same preceding context and user message without duplication.

The browser never adds a system prompt, document excerpts, file metadata, retrieval fields, target URLs, or arbitrary Ollama options. Existing custom models such as `teddy-local` retain their model-defined system behavior.

## Data Models

All persisted records have an explicit version and are validated field by field when loaded.

```ts
type MessageStatus = "complete" | "streaming" | "failed" | "interrupted";

interface Message {
  id: string;
  role: "user" | "assistant";
  content: string;
  status: MessageStatus;
  createdAt: string;             // ISO 8601 UTC
  associatedUserMessageId?: string; // required on assistant records
}

interface Conversation {
  schemaVersion: 1;
  id: string;
  title: string;
  selectedModel: string | null;
  createdAt: string;
  updatedAt: string;
  messages: Message[];
}
```

User messages always have `complete` status. Assistant messages use every status. Conversation titles are derived locally from the first non-whitespace user message by collapsing whitespace and taking at most 60 Unicode code points; an empty conversation uses `New conversation`. IDs come from `crypto.randomUUID()`. Timestamps are display metadata and do not determine transcript order; array position is authoritative.

The wire request deliberately omits browser-only IDs, titles, timestamps, and statuses:

```ts
interface ChatRequest {
  model: string;
  messages: Array<{
    role: "user" | "assistant";
    content: string;
  }>;
}
```

## IndexedDB Persistence

### Database Layout

The browser opens `teddy-web-chat` at version 1 with these stores:

| Store | Key | Value |
|---|---|---|
| `conversations` | conversation `id` | One validated `Conversation` record |
| `meta` | fixed string key | `{ key: "currentConversationId", value: string }` |
| `recovery` | generated recovery ID | Original malformed/unsupported value plus source key and detection time |

The browser uses IndexedDB directly behind a small Promise adapter. It does not use `localStorage`, server storage, cookies, or an external persistence library.

Every logical mutation writes the changed conversation and `currentConversationId` in one read-write transaction. A serialized persistence queue preserves mutation order. Streaming deltas update memory immediately and queue a snapshot no more than once every 250 ms to avoid one transaction per token; `done`, `error`, `stop`, navigation, and page visibility loss request an immediate final flush. A failed transaction does not roll back usable in-memory state. It changes persistence status to `degraded` and shows a content-free notice.

### Restore and Recovery

On startup, the persistence adapter validates database records without coercion:

- Valid conversations are loaded and sorted by `updatedAt`, then ID as a deterministic tie-breaker.
- A missing current ID selects the most recently updated valid conversation.
- A current ID that does not identify a valid record causes a new conversation to be selected.
- Each malformed record is copied by structured clone into `recovery` before it is removed from the active `conversations` store. The original value therefore remains available for future recovery work but is never rendered.
- A malformed `meta` value is similarly copied to `recovery` before replacement.
- If the database has a newer unsupported version and cannot be opened, the browser does not delete, downgrade, or overwrite it. The session runs in memory-only mode and explains that newer local data was preserved.
- If quarantine itself fails, the browser leaves the source record untouched, starts an in-memory conversation, and enters degraded mode.

No recovery notice includes serialized values, message content, database dumps, or titles. The application does not automatically delete the database.

## Responsive and Accessible UI

### Layout

The main page uses a full-height CSS grid with three semantic areas: conversation navigation, active-chat header/transcript, and composer. At widths of 768 CSS pixels and above, the sidebar is a persistent column beside the chat region. Below 768 pixels, it becomes a modal navigation drawer opened by a labeled button and dismissed by its close button, Escape, backdrop activation, or conversation selection.

At the minimum supported viewport of 320×568 CSS pixels:

- Controls may wrap vertically but never force page-level horizontal scrolling.
- Message text uses overflow wrapping for long unbroken content.
- The model selector and submit/stop control retain at least 44×44 CSS pixel pointer targets where applicable.
- The transcript owns vertical scrolling; the composer remains in the active-chat layout without covering focused content.
- Safe-area inset variables are applied on mobile devices.

The transcript uses a bottom sentinel with `IntersectionObserver`. When the sentinel is visible, new deltas scroll it into view after rendering. When it is not visible, no scroll assignment occurs and a labeled “Jump to latest” control appears. This distinguishes deliberate reading from normal follow-the-stream behavior.

### Accessibility Behavior

- A skip link targets the active transcript/composer region.
- The sidebar is a `nav` with an accessible label; the transcript is a labeled region with messages represented as an ordered list.
- User/assistant identity and message status are visible text and programmatically associated with each message.
- The composer has a persistent label and instructions: Enter submits; Shift+Enter inserts a line break. Keyboard handling does not override IME composition.
- Status updates use a stable `role="status"`/`aria-live="polite"` node. Blocking errors use a separate `role="alert"`. Updates never call `focus()`.
- Opening the mobile drawer stores the trigger and focuses its heading or first control. Closing restores focus to the trigger.
- The clear-confirmation dialog uses native `<dialog>` where supported with a tested fallback, traps Tab navigation, closes on Escape, and restores focus to the invoking control.
- New conversation focuses the composer after state and layout updates.
- Every control has a visible `:focus-visible` indicator with sufficient contrast. Disabled reasons are available as nearby text, not only tooltips.
- Color supplements labels, icons, and status text; it is never the sole indication of role, failure, interruption, selection, or focus.
- Motion is reduced under `prefers-reduced-motion`. Zoom and text resizing are not disabled.

WCAG 2.2 AA is verified for the defined workflows through semantic component tests, automated accessibility checks, browser keyboard tests, contrast checks, and a release checklist for items automation cannot establish.

## Backend HTTP Interface

### Route Surface

All browser API operations use `POST` so browsers attach an `Origin` header even for read operations. Browser code uses relative `/api/...` URLs. The route set is fixed:

| Method and path | Request | Success | Purpose |
|---|---|---|---|
| `POST /api/health` | Exact JSON object `{}` | `200 application/json` | Reports `{status:"ok"}` for browser and container readiness. |
| `POST /api/models` | Exact JSON object `{}` | `200 application/json` | Returns `{models: string[]}` sorted deterministically. |
| `POST /api/chat` | `ChatRequest` | `200 application/x-ndjson` | Streams normalized chat events. |
| `OPTIONS /api/*` | Valid preflight only | `204` | Responds only for an exact approved same origin/method/header set. |

Unknown `/api` paths return `404`; known paths with another method return `405` and an `Allow` header. Neither case contacts Ollama. Static serving accepts only `GET` and `HEAD`. It serves fingerprinted assets from `web/dist/public`, applies path containment checks, does not list directories or serve dotfiles/source maps in production, and falls back to `index.html` only for non-API navigation paths. Missing production assets cause startup failure before the listener opens.

`/api/health` does not reveal configuration or contact Ollama. Compose already orders the web service after Ollama health; `/api/models` verifies application-level Ollama connectivity.

### Streaming Protocol

A successful chat response uses UTF-8 newline-delimited JSON. Each line is one complete object:

```ts
type ChatStreamEvent =
  | { type: "start"; requestId: string }
  | { type: "delta"; content: string }
  | { type: "done" }
  | {
      type: "error";
      code: "ollama_unavailable" | "ollama_timeout" | "ollama_rejected" |
            "invalid_ollama_response" | "incomplete_stream" | "response_too_large";
      message: string;
      retryable: boolean;
    };
```

The backend sends `start` once, zero or more nonempty `delta` events in Ollama order, then exactly one terminal `done` or `error` event. It sends `Cache-Control: no-store` and `X-Content-Type-Options: nosniff`. Compression is disabled for streaming so chunks are not buffered. Headers are flushed after validation and successful upstream connection.

Ollama produces JSON lines such as `{message:{role:"assistant",content:"..."},done:false}` and a final `done:true` object. The adapter uses a streaming `TextDecoder`, preserves incomplete UTF-8 sequences between chunks, bounds the pending line, parses each nonblank line as one object, and validates `message.content` and `done`. Content from a terminal Ollama object is forwarded before `done`. EOF without `done:true` produces `incomplete_stream`.

The browser applies the same framing rules to backend events. It treats an invalid event, oversized line, terminal-less EOF, or network disconnect as a failed generation. Events after a terminal event are protocol errors and are ignored after the request is aborted.

Before response headers, failures use an HTTP status and a bounded JSON error envelope:

```json
{"error":{"code":"invalid_request","message":"Request validation failed."}}
```

After streaming starts, failures use the terminal `error` event because the HTTP status has already been sent. Error text never includes request messages, IndexedDB values, raw Ollama response bodies, stack traces, or configured secrets.

## Validation and Ollama Proxy

### Chat Validation

Validation runs before the chat route writes response headers or calls Ollama:

1. Validate Host and Origin.
2. Require exactly `application/json`, allowing a charset parameter only when it is UTF-8.
3. Read the body incrementally and stop at 1,048,576 bytes. Do not trust `Content-Length`; reject an already oversized declared length and still count streamed bytes.
4. Decode strict UTF-8 and parse one JSON value.
5. Require a plain object with exactly `model` and `messages`.
6. Require a nonempty model string with a bounded 256-code-point length.
7. Require `messages` to contain 1 through 200 entries.
8. Require each entry to be a plain object with exactly `role` and `content`.
9. Require role to be exactly `user` or `assistant` and content to be a string.
10. Require every user message to contain no more than 32,000 Unicode code points. Code points are counted with Unicode iteration, not UTF-16 code units.
11. Require the final message to have user role and non-whitespace content.
12. Retrieve a fresh `/api/tags` result and require exact, case-sensitive model membership.

Malformed JSON, duplicate/unsupported fields as represented after parsing, invalid roles, invalid lengths, empty arrays, and schema violations return `400`. Unsupported media types return `415`. Oversized bodies return `413`. Unknown models return `400` with code `model_not_installed`. No failed validation path contacts `/api/chat`; only model-membership validation contacts `/api/tags`.

The backend does not accept a URL, path, options object, system message, tool definition, document context, or generation parameters from the browser. It constructs the only upstream chat payload itself:

```json
{
  "model": "validated exact model name",
  "messages": [{"role":"user or assistant","content":"validated text"}],
  "stream": true
}
```

### Ollama Response Validation

`POST /api/models` accepts only a top-level Ollama object with a `models` array. Each member must be an object with a nonempty `name` or `model` string. Names are de-duplicated and sorted by Unicode code-point order. A malformed member fails the whole operation; partial model lists are not shown.

For chat, each upstream line must be a bounded JSON object with string `message.content` and optional boolean `done`. An Ollama `error` string, malformed JSON, invalid field type, HTTP rejection, timeout, or premature EOF maps to a stable internal error code. The server may record the code, route, status class, request ID, and duration, but never raw body content.

### Bounds and Timeouts

| Bound | Value | Result when exceeded |
|---|---:|---|
| Browser request body | 1,048,576 bytes | `413 request_too_large` |
| Conversation messages | 200 | `400 too_many_messages` |
| User message | 32,000 Unicode code points | `400 message_too_long` |
| Model name | 256 Unicode code points | `400 invalid_model` |
| Ollama model-list body | 1,048,576 bytes | `502 invalid_ollama_response` |
| One Ollama stream line | 262,144 bytes | terminal `invalid_ollama_response` |
| One backend event line in browser | 262,144 bytes | failed generation |
| Assistant content per response | 4,194,304 UTF-8 bytes | abort upstream; terminal `response_too_large` |
| Model discovery deadline | 10 seconds | `504 ollama_timeout` |
| Chat idle interval | 120 seconds | abort upstream; terminal `ollama_timeout` |
| Chat overall deadline | 300 seconds | abort upstream; terminal `ollama_timeout` |
| Graceful shutdown | 10 seconds | abort/destroy remaining connections and exit nonzero if forced |
| User/API error message | 256 characters | truncate or replace with stable generic text |

The chat idle timer resets only after a complete valid Ollama line, preventing a peer from keeping a request alive with partial bytes. Timeout settings may be operator-configurable within documented positive maxima, but the fixed payload and content limits cannot be raised by browser input.

### Cancellation and Shutdown

Each accepted chat owns one upstream `AbortController`. The backend aborts it when the incoming request is aborted, the outgoing response closes, a timeout or size bound fires, or shutdown begins. Abort listeners are removed in `finally` blocks. The active-request registry stores request IDs and controllers, never messages.

On `SIGINT` or `SIGTERM`, the server:

1. Stops accepting new connections.
2. Returns `503 shutting_down` for requests already accepted but not started.
3. Aborts all active Ollama requests.
4. Allows response/socket cleanup until the 10-second deadline.
5. Closes remaining sockets and exits. A forced deadline exit is nonzero.

## Host, Origin, and Local-Only Security

### Startup Configuration

Configuration is parsed before any listener opens:

| Variable | Host default | Docker value | Validation |
|---|---|---|---|
| `WEB_LISTEN_HOST` | `127.0.0.1` | `0.0.0.0` inside container | Host Mode accepts loopback names/addresses only; wildcard is permitted only with explicit container mode. |
| `WEB_PORT` | `3000` | `3000` | Integer 1–65535. |
| `WEB_ALLOWED_HOSTS` | `127.0.0.1:3000,localhost:3000,[::1]:3000` | same public authorities | Comma-separated canonical authorities; no scheme, path, whitespace ambiguity, userinfo, or wildcard. |
| `WEB_ALLOWED_ORIGINS` | matching `http://` loopback origins | matching public origins | Exact HTTP origins only; no credentials, path, query, fragment, opaque origin, wildcard, or external hostname. |
| `OLLAMA_BASE_URL` | `http://127.0.0.1:11434` | `http://ollama:11434` | HTTP base origin only; no credentials, path other than `/`, query, or fragment; hostname must be loopback or the fixed Compose service name `ollama`. |
| `WEB_CONTAINER_MODE` | unset | `1` | Enables container-internal wildcard listen only; it does not relax Host/Origin rules. |

Invalid or empty values identify the environment variable and rule, omit the invalid raw value when it could contain credentials, and exit nonzero before checking the build or opening a socket. The backend does not trust `Forwarded` or `X-Forwarded-*` headers and is not designed to run behind an Internet-facing reverse proxy.

### Per-Request Checks

The request guard runs before route dispatch and static file resolution:

1. Parse the HTTP `Host` authority and require exact membership in `WEB_ALLOWED_HOSTS`.
2. For every `/api` request, require exactly one syntactically valid `Origin` header.
3. Require exact membership in `WEB_ALLOWED_ORIGINS`.
4. Require the Origin authority to equal the validated Host authority and require the configured HTTP scheme. This is the same-origin check.
5. Reject `Origin: null`, suffix/prefix matches, userinfo tricks, alternate ports, malformed IPv6, multiple serialized origins, and DNS names not explicitly configured.

A failed Host request returns `400`; a missing or unapproved API Origin returns `403`. Both stop before body processing and before any Ollama call. Approved API responses may echo only the exact validated origin in `Access-Control-Allow-Origin` and include `Vary: Origin`; the value is never `*`. Preflight permits only `POST`, `Content-Type`, and the fixed API paths. Cookies and credentials are not used.

Host Mode listens on loopback by default. Docker Mode listens on the container interface so the Compose network can reach it, but Compose publishes it as:

```yaml
ports:
  - "127.0.0.1:${WEB_PORT:-3000}:3000"
```

This host binding, not an application header, blocks remote network connections. Compose connects the backend to `http://ollama:11434` on the private default network. The web service does not mount the Docker socket, host source, `docs_to_chat`, `outputs`, model storage, or document-index storage.

## Privacy and Offline Runtime

- Client code uses relative same-origin URLs and contains no external URL for runtime assets, APIs, source maps, update checks, telemetry, or fonts.
- The backend has no generic HTTP client entry point. Its adapter can construct only configured `/api/tags` and `/api/chat` URLs.
- Content Security Policy defaults to `default-src 'self'`; it restricts scripts, styles, images, fonts, and connections to self, forbids objects and framing, and uses no runtime CDN allowances.
- The production build includes local icons and any selected fonts. System fonts are preferred to reduce assets.
- No service worker is required. “Offline” means no Internet dependency while the local backend and installed Ollama models are available, not that chat works while the local server is stopped.
- No analytics, crash reporter, remote logging SDK, update checker, cloud key, or account integration is included.
- Safe logging uses structured event names and generated request IDs. It records method, route template, status, duration, bounded error code, and byte/message counts. It never records request/response bodies, model output, conversation titles, IndexedDB values, query strings, or raw upstream errors.
- Browser errors use stable codes and actionable local guidance such as checking whether Ollama is running or retrying model discovery. They do not interpolate message content or persistence values.

## Error Handling

| Condition | HTTP/stream behavior | Browser behavior |
|---|---|---|
| Invalid Host | `400 invalid_host` | Generic local configuration error if a page request can display it. |
| Missing/unapproved Origin | `403 origin_forbidden` | No Ollama call; API error shown without request data. |
| Wrong media type | `415 unsupported_media_type` | Keep composer/conversation state and show correction. |
| Invalid JSON/schema/limits | `400`, or `413` for body bytes | Keep user-visible draft when rejected before generation; identify the named limit only. |
| Model no longer installed | `400 model_not_installed` | Clear invalid selection, reload models, require selection. |
| Empty model list | `200 {models:[]}` | Disable submit and show local `ollama pull ...` guidance. |
| Model discovery unavailable/malformed | bounded `502/504` | Show connection guidance and Retry models control. |
| Ollama rejects before stream | bounded `502` | Mark assistant failed and retain user message. |
| Ollama fails after stream starts | terminal `error` event | Retain partial assistant as failed and expose Retry. |
| Client Stop | upstream abort; response may close without terminal event | Mark assistant interrupted, not failed. |
| Unexpected client disconnect | upstream abort | On surviving page state, mark failed/interrupted according to locally initiated stop flag. |
| Incomplete stream | terminal `incomplete_stream` when possible | Mark failed and offer Retry. |
| IndexedDB corruption | no server effect | Quarantine/preserve data, start new in-memory conversation, show recovery notice. |
| IndexedDB write rejection | no server effect | Continue in memory, enter degraded state, show persistence notice. |
| Missing production build | no listener | Print bounded startup error and exit nonzero. |

The client distinguishes a locally requested abort from network loss. Only the former produces `interrupted`; unexpected loss produces `failed` plus reconnect-and-retry guidance.

## Development and Production Operation

### Root Commands

The root package scripts provide one entry point per workflow:

```text
npm run web:install     # non-interactive npm ci plus local browser-test dependency setup
npm run web:dev         # Vite and Node watch processes; long-running
npm run web:build       # one-shot client and server production build
npm run web:start       # serve the existing production build
npm run web:test        # all non-watch web and Python regression suites
```

`web:dev` is a small Node supervisor, not a shell-specific environment expression. It starts Vite on `127.0.0.1:5173` and the backend on `127.0.0.1:3000`, forwards termination to both, and exits if either child fails. Vite proxies relative `/api` requests to the backend while preserving the original Host. Development configuration explicitly permits the `127.0.0.1:5173` Host/Origin pair. The browser still observes one origin and never calls port 3000 directly.

The production build creates only:

```text
web/dist/public/       # index.html and fingerprinted local client assets
web/dist/server/       # compiled Node ESM backend
```

The build clears these two generated directories first and fails on type checking, bundling errors, external runtime references, or server compilation errors. `web:start` validates both outputs before binding. Production serves the client and API from `http://127.0.0.1:3000` by default.

The README documents commands from the Project Root. It tells users to run the long-lived development/start commands in their own terminal and uses non-watch forms for build and test commands.

## Docker Design

A new `Dockerfile.web` leaves the existing Python `Dockerfile` unchanged:

```dockerfile
FROM node:22-alpine AS build
WORKDIR /build
COPY package.json package-lock.json tsconfig.json ./
COPY web ./web
RUN npm ci
RUN npm run web:build

FROM node:22-alpine AS runtime
ENV NODE_ENV=production
WORKDIR /app
COPY --from=build --chown=node:node /build/web/dist ./web/dist
USER node
EXPOSE 3000
CMD ["node", "web/dist/server/index.js"]
```

The implementation pins an exact supported image patch or immutable digest in the final file. Build context exclusions keep `.git`, `.kiro`, `node_modules`, Python caches, tests' temporary directories, outputs, documents, indexes, and local models out of image layers. Because the server uses Node built-ins at runtime, the final stage needs no development dependencies. If a runtime package becomes necessary, only locked production dependencies are copied/installed in the final stage.

Compose adds, without replacing existing services:

```yaml
web:
  build:
    context: .
    dockerfile: Dockerfile.web
  depends_on:
    ollama:
      condition: service_healthy
  environment:
    WEB_CONTAINER_MODE: "1"
    WEB_LISTEN_HOST: 0.0.0.0
    WEB_PORT: "3000"
    WEB_ALLOWED_HOSTS: "127.0.0.1:3000,localhost:3000,[::1]:3000"
    WEB_ALLOWED_ORIGINS: "http://127.0.0.1:3000,http://localhost:3000,http://[::1]:3000"
    OLLAMA_BASE_URL: http://ollama:11434
  ports:
    - "127.0.0.1:3000:3000"
  read_only: true
  tmpfs:
    - /tmp
  restart: unless-stopped
```

The actual service adds a health check that calls `POST /api/health` with configured Host, Origin, and JSON headers using Node available in the image. It does not require `curl`. The web container has no persistent volume because conversations belong to browser IndexedDB. `docker compose down` retains the existing `ollama-models` and `document-index` volumes.

Documented Docker commands are:

```powershell
docker compose build web
docker compose up -d web
docker compose ps
docker compose logs web
docker compose down
```

The stop command omits `-v`/`--volumes`. Existing `ollama`, `init`, and `cli` definitions, profiles, health behavior, mounts, and volumes remain present.

## Existing Python Compatibility

The web implementation imports no Python module and changes no Python command contract. Compatibility rules are:

- `python .\chat.py`, `python .\ask.py`, `python .\doc_chat.py`, and `python .\init_models.py` continue to run without Node dependencies installed.
- Existing batch and PowerShell launch/build scripts remain available.
- The Python CLI remains free to use its system prompt behavior and system-role message internally. The web backend accepts only user/assistant roles from the browser.
- `docker compose run --rm init` retains model pull/create/verification behavior.
- `docker compose run --rm cli ...` retains stdin/TTY, model options, document-index volume, read-only document bind, and writable outputs bind.
- The web service shares only Ollama's API/network. It does not share Python output files, document index data, or browser conversations.
- `doc_chat.py` remains the only document-chat workflow in this release. User-facing web documentation labels document chat as a follow-up and directs current users to the Python workflow.

## Correctness Properties

*A property is a characteristic or behavior that should hold true across all valid executions of a system, essentially a formal statement about what the system should do. Properties connect the requirements to machine-verifiable correctness across generated inputs.*

The reflection step consolidated closely related candidates before numbering. Composer validity, active-generation exclusion, and submission were combined because they define one submission gate. Stream forwarding, client concatenation, and successful completion were combined as one ordered projection invariant. Initial failure, stop, retry failure, and connection loss share a content-preservation invariant but retain separate terminal statuses. Persistence write/restore candidates became one round-trip property. New, clear, and select actions remain one collection-transformation property. Request schema, roles, unsupported fields, and no-forward behavior became one strict-validation property; independent byte/code-point/count boundaries remain separate because they use different units and status codes. Error redaction across proxy, logs, and UI became one non-disclosure property.

### Property 1: Submission gating is exact and duplicate-safe

For any composer string, installed-model state, selected model, conversation, and active-generation state, submission starts exactly once only when the string contains a non-whitespace code point, the selected model is installed, and that conversation has no active generation; otherwise it starts no request and leaves the conversation without a duplicate user message.

**Validates: Requirements 1.5, 1.7, 1.8, 2.5, 2.6**

### Property 2: Model presentation and reconciliation are deterministic

For any valid installed-model response order and any persisted selected model, the client presents each unique model exactly once in Unicode code-point order, restores the persisted selection exactly when it is a member of that set, and otherwise requires a new selection.

**Validates: Requirements 2.2, 2.4, 2.5**

### Property 3: Model selection changes only the active conversation

For any conversation collection, active conversation, and installed model, selecting that model changes the active conversation's selected model to the exact value while preserving every other conversation.

**Validates: Requirements 2.3, 5.5**

### Property 4: Accepted chat requests map to one confined Ollama payload

For any request accepted by chat validation, the sole upstream chat request targets the configured Ollama base URL plus `/api/chat` and contains exactly the validated model, the ordered role/content messages, and `stream: true`, regardless of URL-like or option-like text in browser-controlled content.

**Validates: Requirements 3.2, 8.12, 10.3, 14.1**

### Property 5: Streaming is an ordered projection

For any finite sequence of valid Ollama chunks ending in `done:true`, and for any fragmentation of their UTF-8 bytes across transport reads, backend delta events preserve content order and the client's completed assistant content equals the concatenation of Ollama `message.content` values in that order.

**Validates: Requirements 3.3, 3.4, 3.6**

### Property 6: Every non-successful generation preserves recoverable state

For any conversation and any generated content prefix, a stream failure or unexpected disconnect retains the submitted user message and that exact prefix in a failed assistant record; a locally requested stop retains the same data in an interrupted assistant record, including an empty prefix, and no terminal path leaves an active generation.

**Validates: Requirements 3.8, 4.3, 4.4, 4.7, 4.8**

### Property 7: Terminal-less streams fail as incomplete

For any finite sequence of otherwise valid nonterminal Ollama chunks, upstream EOF without a `done:true` marker emits no successful completion and produces an `incomplete_stream` terminal failure.

**Validates: Requirements 3.7**

### Property 8: Retry replaces one assistant without duplicating its user

For any conversation ending in a failed or interrupted assistant response, retry sends the same ordered context through its associated user message with the current selected model, leaves that user message exactly once, and replaces the target assistant with exactly one new streaming assistant record.

**Validates: Requirements 4.5, 4.6, 4.7**

### Property 9: IndexedDB persistence round-trips valid chat state

For any valid conversation collection and current conversation ID, after the serialized persistence queue commits and a new store instance restores the same database, the restored conversations, message order/status/content, selected models, and current ID are semantically equal to the persisted state.

**Validates: Requirements 5.1, 5.2**

### Property 10: Conversation actions preserve collection invariants

For any valid conversation collection, creating a conversation adds exactly one empty active conversation without altering existing records; confirmed clearing empties exactly the selected conversation; and selecting an existing conversation changes only the current ID and displayed conversation/model.

**Validates: Requirements 5.3, 5.4, 5.5**

### Property 11: Strict request validation has no chat side effect

For any JSON value that is not an exact valid chat object, including arbitrary extra fields, invalid role strings, missing fields, wrong types, empty message lists, or a non-user final message, the backend returns `400` and performs zero `/api/chat` requests.

**Validates: Requirements 8.3, 8.4, 8.10**

### Property 12: Independent request bounds use their specified units

For any chat body, the backend accepts each user content length through 32,000 Unicode code points and message count through 200 when all other fields are valid, rejects the first larger value with `400`, and rejects the first body byte beyond 1,048,576 with `413`, independent of UTF-8 or UTF-16 representation size.

**Validates: Requirements 8.6, 8.7, 8.8**

### Property 13: Model authorization is exact set membership

For any installed-model set and requested model string, chat passes model authorization exactly when the requested string is an exact case-sensitive member of the freshly validated set; no prefix, suffix, normalization, or case variant is accepted as a substitute.

**Validates: Requirements 8.5**

### Property 14: Host, origin, and CORS decisions use exact same-origin membership

For any configured allowed Host/Origin sets and any request Host/Origin pair, an API request proceeds exactly when both values are syntactically valid exact members and their authorities match; every other pair returns before Ollama access, and any CORS allow-origin response is either the exact validated Origin or absent, never a wildcard.

**Validates: Requirements 9.4, 9.5, 9.7**

### Property 15: Invalid startup configuration never opens a listener

For any invalid listen host, port, allowed Host, allowed Origin, Ollama base URL, or bounded timeout value, startup returns nonzero, identifies the setting and rule without exposing credentials, and performs no listen operation.

**Validates: Requirements 9.8**

### Property 16: Errors and logs do not disclose local content

For any sentinel strings placed in messages, partial Ollama bodies, conversation titles, or malformed IndexedDB values, every bounded API error, stream error, browser notice, access log, application log, and shutdown log omits those sentinels while retaining a stable error code and actionable content-free description.

**Validates: Requirements 8.11, 10.6, 10.8**

## Testing Strategy

The automated suite uses Vitest for pure client/server units, Vue Test Utils for components, fake IndexedDB for persistence, a local Node Ollama stub for protocol integration, Playwright for real-browser workflows and viewport checks, axe-core for automated accessibility checks, Docker Compose smoke scripts, and the existing Python unittest suite. All commands use one-shot/non-watch modes in automation.

### Unit Tests

Server unit tests cover:

- Configuration parsing, canonical Host/Origin handling, local Ollama URL restrictions, and startup-before-listen failure.
- Strict media type, JSON schema, role, field, code-point, message-count, and body-byte validation.
- Model response parsing, de-duplication, deterministic sorting, and malformed-response rejection.
- NDJSON parsing across every relevant byte boundary, split UTF-8 characters, blank lines, malformed lines, completion, EOF, timeout, and size limits.
- Error mapping, 256-character bounds, safe structured logs, and upstream destination construction.
- Active request registration, client abort propagation, timer cleanup, and shutdown state transitions.

Client unit tests cover:

- Submission gate, Unicode whitespace, code-point counting, title derivation, and context construction.
- Stream event parsing, ordered concatenation, terminal handling, and local-abort versus connection-loss classification.
- Retry replacement, clear/new/select transformations, model reconciliation, and deterministic conversation ordering.
- IndexedDB schema validation, serialized writes, round-trip restoration, quarantine, unsupported-version preservation, and rejected-transaction degraded mode.

### Property-Based Tests

A TypeScript property-testing library runs at least 100 generated cases per property. I/O is replaced by bounded in-memory adapters or local stubs so property tests remain fast. Each test includes the traceability label:

```text
Feature: web-chat-ui, Property 5: Streaming is an ordered projection
```

Generators include arbitrary Unicode and whitespace, surrogate pairs, model sets and near matches, ordered histories, valid and single-fault JSON objects, byte fragmentation, malformed stream endings, origin/authority confusables, sentinel secrets, and IndexedDB-valid records. Infrastructure facts, visual layout, Docker behavior, and third-party Ollama behavior use examples or integration tests rather than property testing.

### Vue Component and Accessibility Tests

Component tests render idle, loading, empty-model, generating, interrupted, failed, recovery, degraded-persistence, mobile, desktop, and dialog states. They verify:

- Required landmarks and accessible control names.
- Chronological and role-distinct message output.
- Enter submission, Shift+Enter multiline input, and IME composition safety.
- Submit/Stop replacement, duplicate-submit prevention, Stop, Retry, model selection, and retry-model behavior.
- Stable live-region updates without focus movement.
- New-conversation focus, drawer focus entry/return, dialog focus containment, Escape, and focus restoration.
- Textual status independent of color and automated axe results with no serious/critical violations.

### Backend Integration Tests

A local stub exposes only `/api/tags` and `/api/chat` and records sanitized call metadata. Tests cover:

- Model discovery success, empty list, malformed response, HTTP error, connection refusal, and timeout.
- Ordered streaming, arbitrary transport fragmentation, completion, terminal-less EOF, malformed chunks, upstream rejection, idle/overall timeout, response-size bound, and browser interruption.
- Zero upstream chat calls for Host, Origin, media type, JSON, schema, role, model, length, count, body-size, or extra-field rejection.
- Client disconnect and server shutdown abort the corresponding stub request.
- No route can select an arbitrary upstream path or host.
- API and logs contain no generated sentinel content.

### Browser Integration and Responsive Tests

Playwright starts the compiled production server against the local stub. Tests use viewport widths 320, 767, 768, and 1280 CSS pixels, with at least 568 pixels of height at the minimum width. They verify:

- No page-level horizontal overflow and all required controls remain operable.
- Persistent desktop sidebar at 768/1280 and dismissible drawer at 320/767.
- Follow-latest behavior when at bottom and preserved scroll position plus return control when scrolled away.
- Conversation creation, switching, clearing, reload restoration, selected-model restoration, malformed persistence recovery, and persistence failure behavior.
- Streaming, Stop before/after content, Retry, connection loss, and model retry workflows.
- Keyboard-only operation, visible focus, live announcements, dialog behavior, and axe checks.
- A network observer sees only the page origin. The test environment denies external network access.

### Production and Privacy Smoke Tests

- Run the production build and recursively inspect HTML, CSS, JavaScript, source maps when retained for testing, and manifests for external runtime URLs.
- Serve the build with external network denied and complete model discovery and a streamed chat against local services.
- Verify Content Security Policy and other response headers.
- Verify startup fails nonzero when `web/dist/public` or compiled server assets are absent.
- Enumerate routes and verify arbitrary `/api/...` and path traversal attempts are rejected.
- Send termination signals with active streams and verify bounded shutdown.
- Confirm no telemetry dependency or network request exists.

### Docker and Compatibility Tests

- Run `docker compose config` and assert `ollama`, `init`, `cli`, and `web` remain present with existing named volumes and mounts.
- Assert the web published port has host IP `127.0.0.1`, while the container uses `ollama:11434` internally.
- Delay Ollama health and verify web startup/readiness waits for it.
- Build and start web, inspect its health, stream one stub/real local response, and stop with `docker compose down`.
- Seed model and document-index volumes, stop without `-v`, recreate, and verify retention.
- Create browser conversations and verify `outputs`, `docs_to_chat`, and the document-index volume do not change.
- Run existing Python tests with no `node_modules` present.
- Run representative existing host and Docker CLI commands, including initialization and `doc_chat.py`, in their appropriate integration environment.

### Aggregate Non-Watch Command

`npm run web:test` runs, in order, type checking, unit/property tests with `vitest --run`, component/accessibility tests, backend integration tests, production build/privacy smoke checks, Playwright tests with a non-interactive reporter, Compose static checks when Docker is available, and `python -m unittest discover -s tests -p "test_*.py"`. Any child failure stops the aggregate command, preserves the failing suite name in output, and returns nonzero. Docker-required tests are a named release profile rather than silently skipped in release verification.

Manual release checks remain for screen-reader output quality, 200%/400% zoom, high contrast, and a second-host network attempt because automated checks cannot establish all applicable WCAG or network-environment behavior.

## Requirement Traceability

| Requirement area | Design sections |
|---|---|
| 1. Vue Browser Chat Interface | Vue Application Design; Store Actions and Invariants; Component Tests; Properties 1 and 5 |
| 2. Model Discovery and Selection | Request Flow; Application State; Ollama Response Validation; Properties 1–3 and 13 |
| 3. Streaming Chat | Streaming Protocol; Context Construction; Properties 4–7 |
| 4. Interruption and Retry | Store Actions and Invariants; Cancellation and Shutdown; Properties 6 and 8 |
| 5. Conversation Persistence | Data Models; IndexedDB Persistence; Properties 9–10 |
| 6. Responsive Presentation | Responsive and Accessible UI; Browser Integration Tests |
| 7. Accessibility | Accessibility Behavior; Component and Accessibility Tests |
| 8. Narrow Proxy and Validation | Backend HTTP Interface; Validation and Ollama Proxy; Properties 4 and 11–13 |
| 9. Origin and Localhost Exposure | Host, Origin, and Local-Only Security; Docker Design; Properties 14–15 |
| 10. Offline Privacy | Privacy and Offline Runtime; Production and Privacy Tests; Properties 4 and 16 |
| 11. Docker and Existing Compatibility | Docker Design; Existing Python Compatibility; Docker and Compatibility Tests |
| 12. Development and Production | Development and Production Operation; Docker Design; Aggregate Command |
| 13. Automated Verification | Testing Strategy |
| 14. Release Scope | Non-Goals; Context Construction; Existing Python Compatibility |
