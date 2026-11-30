# Design Document: Repository Root Organization

## Overview

This design reorganizes `C:\App\LoAI` by usage while preserving the repository's command and data contracts. Conventional project files remain at the root. Python implementation moves into `src/loai`; PowerShell implementations move into `scripts/windows`; operational documentation moves into `docs/operations`; Python tests move into `tests/python`; model configuration moves into `config`; and host runtime input, output, and generated index state move into `runtime`.

Established root command paths remain available through thin launchers. Root Python launchers delegate to `src.loai` modules. Root PowerShell launchers delegate to `scripts/windows`. Existing batch launchers remain at root because their double-click paths are user-facing entry points. These launchers are compatibility interfaces rather than duplicate implementations.

The design does not move root package manifests, lockfiles, Compose or Docker entry files, ignore files, TypeScript/Vite configuration, `.kiro`, `web`, or `web-tests`. This follows common tool discovery conventions and avoids rewriting the module structure owned by the `web-chat-ui` specification. The design updates only path references affected by the Python, test, configuration, documentation, and runtime-data moves.

### Local Research Findings

The design is based on direct repository inspection and reference searches:

- `ask.py`, `chat.py`, `doc_chat.py`, and `init_models.py` import root `ollama_client.py` and `runtime_config.py` as top-level modules.
- `ask.py` and `chat.py` resolve `prompts/system.txt` relative to their own file location. Moving implementation requires Project_Root-based prompt resolution.
- `runtime_config.py` derives defaults from its own parent and currently points to root `docs_to_chat`, `outputs`, `index.json`, and `Modelfile`. Moving the module without changing root discovery would break every host default.
- Python tests import root modules directly, patch names such as `init_models._read_modelfile`, and resolve fixtures relative to `tests`. Imports, patch targets, discovery roots, and fixture paths must change together.
- Root batch files use `%~dp0`, which is suitable for retaining stable double-click launchers. Root PowerShell scripts use `$PSScriptRoot` as if implementation and configuration are colocated, so relocated implementations need an explicit Project_Root calculation.
- `compose.yaml` binds the Project_Root to `/workspace`, defaults document and output host binds to `./docs_to_chat` and `./outputs`, invokes root `init_models.py` and `chat.py`, points `LOAI_MODELFILE` to `/workspace/Modelfile`, and keeps the Docker document index in the `document-index` named volume at `/var/lib/loai/index.json`.
- `package.json` runs Python discovery from `tests` and web tests from `web-tests`. Only the Python discovery path needs relocation.
- `README.md`, `LOCAL-AI-OFFLINE-SETUP.md`, and `docs_to_chat/WELCOME.md` contain old command and data paths.
- `.gitignore` and `.dockerignore` name root runtime paths and generated caches. Both need path-aware updates while retaining broad cache exclusions.
- Root `index.json`, root `__pycache__`, and numerous `tests/tmp*` directories exist. The index is runtime state eligible for a guarded move; caches and temporary test directories are cleanup targets.
- The current `web-chat-ui` design explicitly owns `web`, `web-tests`, root Node tooling, and planned web Docker integration. This design leaves those structures intact and changes only references that point to relocated Python tests or runtime/configuration paths.
- Repository status and tracked-file enumeration could not be obtained in the current sandbox because Git attempted to open an unavailable `/dev/null`. Migration tooling therefore cannot assume tracked status and must perform its own destination, content, and digest preflight.

### Design Decisions

1. **Keep conventional tooling at root.** Root package metadata, Compose/Docker entry files, ignore files, TypeScript/Vite configuration, README, `.kiro`, `web`, and `web-tests` stay where current tools and specs expect them.
2. **Use a real Python package plus root command adapters.** `src/loai` owns all Python behavior. Four root Python files remain as thin launchers for established commands. Shared implementation modules have no root compatibility copies.
3. **Keep double-click entry paths.** Batch launchers remain at root. PowerShell logic moves, while root PowerShell files become thin forwarding launchers.
4. **Group mutable host data under `runtime`.** `runtime/docs_to_chat`, `runtime/outputs`, and `runtime/state/index.json` separate user data and generated state from source. Docker container targets and named volumes do not change.
5. **Group model inputs under `config`.** The prompt moves to `config/prompts/system.txt`; the generated Ollama file moves to `config/ollama/Modelfile`.
6. **Preserve web-owned structures.** `web` and `web-tests` do not move. Root Node configs remain at root. The Python test command changes from `tests` to `tests/python` only.
7. **Use manifest-driven migration and rollback.** No destination is overwritten. Every completed operation is journaled. Persistent-data digests are compared before acceptance.
8. **Do not treat generated caches as source.** Python bytecode and `tests/tmp*` are deleted or ignored, never moved into the Target_Tree.

## Architecture

```mermaid
flowchart TD
    Root[Project Root]
    Root --> Conventional[Conventional root files]
    Root --> Launchers[Compatibility launchers]
    Root --> Src[src/loai Python package]
    Root --> Scripts[scripts/windows and scripts/repository]
    Root --> Config[config prompts and Ollama model]
    Root --> Runtime[runtime documents outputs state]
    Root --> Docs[docs/operations]
    Root --> PyTests[tests/python]
    Root --> Web[web]
    Root --> WebTests[web-tests]

    Launchers --> Src
    Launchers --> Scripts
    Src --> Config
    Src --> Runtime
    Scripts --> Config
    Scripts --> Src
    PyTests --> Src
    Conventional --> Web
    Conventional --> WebTests
```

The architecture has four boundaries:

1. **Tool-discovery boundary:** Files whose tools conventionally discover them at root remain at root.
2. **Compatibility boundary:** Root launchers preserve established human and Docker command paths while containing no application logic.
3. **Source/data boundary:** `src`, `scripts`, `config`, and `docs` are source-controlled organization areas; `runtime` contains mutable host data and generated state.
4. **Spec-ownership boundary:** The organization change does not restructure `web` or `web-tests`; it only adjusts affected references around them.

## Root Inventory and Disposition

| Current root entry | Disposition | Rationale |
|---|---|---|
| `.dockerignore` | Retain and update | Conventional Docker build-context file. |
| `.gitignore` | Retain and update | Conventional source-control ignore file. |
| `.kiro/` | Retain | Specification ownership remains unchanged. |
| `README.md` | Retain and update | Conventional repository entry document. |
| `package.json`, `package-lock.json` | Retain and update references only | Root Node workspace ownership. |
| `compose.yaml` | Retain and update paths only | Conventional Compose entry and stable service ownership. |
| `Dockerfile` | Retain | Existing Python image entry file and build context. |
| `tsconfig.json`, `tsconfig.client.json`, `tsconfig.server.json` | Retain | Tool-required root TypeScript configuration. |
| `vite.config.ts` | Retain | Root Vite configuration used by package commands. |
| `web/` | Retain | Owned by the `web-chat-ui` structure. |
| `web-tests/` | Retain | Owned by the `web-chat-ui` test structure. |
| `ask.py`, `chat.py`, `doc_chat.py`, `init_models.py` | Move implementation; create thin root launchers | Preserve command paths without duplicate behavior. |
| `ollama_client.py`, `runtime_config.py` | Move to `src/loai` | Shared implementation, not user entry points. |
| `SETUP.ps1`, `build-my-model.ps1` | Move implementation; create thin root launchers | Preserve established PowerShell commands. |
| `START-ASK.bat`, `START-CHAT.bat`, `build-my-model.bat` | Retain and update delegation only if needed | Stable double-click interfaces. |
| `LOCAL-AI-OFFLINE-SETUP.md` | Move | Operational documentation belongs under `docs/operations`. |
| `prompts/` | Move | Model input configuration belongs under `config/prompts`. |
| `Modelfile` | Move | Ollama model configuration belongs under `config/ollama`. |
| `docs_to_chat/` | Move with content verification | Mutable document input belongs under `runtime`. |
| `outputs/` | Move with content verification | Mutable saved output belongs under `runtime`. |
| `index.json` | Guarded move when present and valid | Generated document index belongs under runtime state. |
| `tests/` | Move source tests and fixtures to `tests/python`; remove generated temp/cache entries | Separates Python tests while preserving web test ownership. |
| `__pycache__/` | Delete and ignore | Generated cache, not migration input. |

The implementation must repeat this inventory at migration time. A new root file that appears after this design is not moved automatically. The migration preflight reports the new entry for classification.

## Target Tree

```text
C:\App\LoAI\
├── .dockerignore
├── .gitignore
├── .kiro\
├── README.md
├── package.json
├── package-lock.json
├── compose.yaml
├── Dockerfile
├── Dockerfile.web                 # retained here if created by web-chat-ui
├── tsconfig.json
├── tsconfig.client.json
├── tsconfig.server.json
├── vite.config.ts
├── ask.py                         # thin compatibility launcher
├── chat.py                        # thin compatibility launcher
├── doc_chat.py                    # thin compatibility launcher
├── init_models.py                 # thin compatibility launcher
├── SETUP.ps1                      # thin compatibility launcher
├── build-my-model.ps1             # thin compatibility launcher
├── START-ASK.bat                  # stable double-click launcher
├── START-CHAT.bat                 # stable double-click launcher
├── build-my-model.bat             # stable double-click launcher
├── config\
│   ├── ollama\
│   │   └── Modelfile
│   └── prompts\
│       └── system.txt
├── docs\
│   └── operations\
│       └── LOCAL-AI-OFFLINE-SETUP.md
├── runtime\
│   ├── docs_to_chat\
│   │   └── WELCOME.md
│   ├── outputs\
│   │   └── .gitkeep
│   └── state\
│       └── index.json             # generated/ignored when present
├── scripts\
│   ├── repository\
│   │   ├── layout-manifest.json
│   │   ├── migrate-layout.ps1
│   │   ├── rollback-layout.ps1
│   │   └── validate-layout.ps1
│   └── windows\
│       ├── setup.ps1
│       └── build-my-model.ps1
├── src\
│   └── loai\
│       ├── __init__.py
│       ├── ask.py
│       ├── chat.py
│       ├── doc_chat.py
│       ├── init_models.py
│       ├── ollama_client.py
│       └── runtime_config.py
├── tests\
│   └── python\
│       ├── fixtures\
│       ├── test_ask.py
│       ├── test_chat.py
│       ├── test_doc_chat.py
│       ├── test_init_models.py
│       ├── test_ollama_client.py
│       └── test_runtime_config.py
├── web\                          # unchanged ownership and module structure
└── web-tests\                    # unchanged ownership and test structure
```

`runtime/state/migrations/<migration-id>` is created only during migration. It contains the checkpoint and operation journal. A successful migration may retain the compact checkpoint metadata until explicit operator cleanup; it does not retain duplicate implementation or user-data copies.

## Explicit Old-Path to New-Path Migration Map

| Old path | New path or retained interface | Action |
|---|---|---|
| `ask.py` | `src/loai/ask.py` plus new root `ask.py` | Move implementation; add delegation launcher. |
| `chat.py` | `src/loai/chat.py` plus new root `chat.py` | Move implementation; add delegation launcher. |
| `doc_chat.py` | `src/loai/doc_chat.py` plus new root `doc_chat.py` | Move implementation; add delegation launcher. |
| `init_models.py` | `src/loai/init_models.py` plus new root `init_models.py` | Move implementation; add delegation launcher. |
| `ollama_client.py` | `src/loai/ollama_client.py` | Move and update package-relative imports and tests. |
| `runtime_config.py` | `src/loai/runtime_config.py` | Move, update Project_Root discovery, and update tests. |
| `SETUP.ps1` | `scripts/windows/setup.ps1` plus new root `SETUP.ps1` | Move logic; add forwarding launcher with matching parameters. |
| `build-my-model.ps1` | `scripts/windows/build-my-model.ps1` plus new root `build-my-model.ps1` | Move logic; add forwarding launcher. |
| `START-ASK.bat` | `START-ASK.bat` | Retain; continue invoking root compatibility command. |
| `START-CHAT.bat` | `START-CHAT.bat` | Retain; continue invoking root compatibility command. |
| `build-my-model.bat` | `build-my-model.bat` | Retain; continue invoking root PowerShell launcher. |
| `LOCAL-AI-OFFLINE-SETUP.md` | `docs/operations/LOCAL-AI-OFFLINE-SETUP.md` | Move and update path examples. |
| `prompts/system.txt` | `config/prompts/system.txt` | Move preserving bytes. |
| `Modelfile` | `config/ollama/Modelfile` | Move preserving initial bytes; model-build workflow continues to regenerate this destination. |
| `docs_to_chat/**` | `runtime/docs_to_chat/**` | Same-volume directory move preserving relative names and bytes. |
| `outputs/**` | `runtime/outputs/**` | Same-volume directory move preserving relative names and bytes. |
| `index.json` | `runtime/state/index.json` | Move if present after format/readability preflight; otherwise omit and permit rebuild. |
| `tests/test_*.py` | `tests/python/test_*.py` | Move and update package imports and patch targets. |
| `tests/fixtures/**` | `tests/python/fixtures/**` | Move preserving fixture-relative structure. |
| `tests/tmp*/**` | no destination | Delete as generated temporary test data. |
| `tests/__pycache__/**` | no destination | Delete as generated cache. |
| `__pycache__/**` | no destination | Delete as generated cache. |
| `.gitignore` | `.gitignore` | Retain; update runtime, state, cache, and temporary-directory patterns. |
| `.dockerignore` | `.dockerignore` | Retain; update relocated runtime/config/test exclusions without excluding required build inputs. |
| `compose.yaml` | `compose.yaml` | Retain; update default host binds and `LOAI_MODELFILE` only. |
| `package.json` | `package.json` | Retain; update Python test discovery path only. |
| `README.md` | `README.md` | Retain; update links and direct paths while documenting compatibility commands. |
| `web/**` | `web/**` | No move. |
| `web-tests/**` | `web-tests/**` | No move. |
| `.kiro/**` | `.kiro/**` | No implementation move; existing specs remain historical planning records. |

## Components and Interfaces

### Python Package and Launchers

`src/loai` becomes a regular package with `__init__.py`. Internal imports become relative, for example `from .ollama_client import OllamaClient`. The package modules retain their current public functions and classes so behavioral tests move without redesign.

Each root Python launcher contains only:

1. An import of the corresponding package `main` function.
2. An `if __name__ == "__main__"` guard.
3. Exit translation when the implementation returns an integer.

The launchers do not contain path constants, model defaults, network logic, document logic, or persistence logic. Direct commands are `python -m src.loai.ask`, `python -m src.loai.chat`, `python -m src.loai.doc_chat`, and `python -m src.loai.init_models`. Compatibility commands remain the root script forms.

### Project Root and Runtime Configuration

`src/loai/runtime_config.py` derives the Project_Root from `Path(__file__).resolve().parents[2]`. Defaults become:

```text
docs_dir      = Project_Root / "runtime" / "docs_to_chat"
outputs_dir   = Project_Root / "runtime" / "outputs"
index_path    = Project_Root / "runtime" / "state" / "index.json"
modelfile     = Project_Root / "config" / "ollama" / "Modelfile"
system_prompt = Project_Root / "config" / "prompts" / "system.txt"
```

The existing absolute environment overrides retain their names and validation. `system_prompt` is an internal configuration field because ask/chat currently rely on file-relative lookup. No new environment variable is required. Tests constructing `RuntimeConfig` add this field explicitly.

### Windows Launchers and Implementations

Root `SETUP.ps1` declares the existing `ChatModel` and `EmbedModel` parameters and forwards `@PSBoundParameters` to `scripts/windows/setup.ps1`. Root `build-my-model.ps1` forwards remaining arguments to `scripts/windows/build-my-model.ps1`. Both resolve targets from root `$PSScriptRoot`.

Each implementation computes:

```powershell
$ProjectRoot = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path
```

The setup implementation reads `config\ollama\Modelfile`. The model-build implementation reads `config\prompts\system.txt`, writes `config\ollama\Modelfile`, and invokes the same Ollama create command. Batch launchers continue to call root compatibility files so their paths, prompt behavior, and pause-on-error behavior remain stable.

### Docker Compose

The Project_Root remains the Docker build context and `/workspace` read-only bind. The root Python launchers preserve current Compose commands. Compose path changes are limited to:

```yaml
LOAI_MODELFILE: /workspace/config/ollama/Modelfile
LOAI_DOCS_HOST_PATH default: ./runtime/docs_to_chat
LOAI_OUTPUTS_HOST_PATH default: ./runtime/outputs
```

Container targets remain `/data/docs`, `/data/outputs`, `/var/lib/loai/index.json`, and `/workspace`. Named volumes remain `ollama-models` and `document-index`. No volume migration or rename occurs. The web service planned by `web-chat-ui` remains independent and receives path-reference adjustments only if its eventual implementation names moved Python tests or model/runtime paths.

### Test Layout

Python tests move under `tests/python` with fixtures below that directory. Imports target `src.loai`; mock patch strings target package-qualified modules. The root test command becomes:

```powershell
python -m unittest discover -s tests/python -p "test_*.py"
```

`package.json` changes only `web:test:python` to use the relocated discovery root. Existing `web-tests` commands and directories remain unchanged.

### Migration Tooling

`scripts/repository/layout-manifest.json` is the source of truth for retained entries, moves, launcher replacements, reference-update categories, persistent-data paths, and cleanup patterns. The PowerShell migration tools use literal paths resolved under the Project_Root and reject traversal or destinations outside it.

`migrate-layout.ps1` performs:

1. Inventory comparison and unresolved-entry reporting.
2. Destination-absence and source-readability preflight.
3. SHA-256 digest capture for documents, outputs, prompt, and Modelfile.
4. Migration checkpoint and empty operation journal creation.
5. Same-volume moves in dependency order.
6. Launcher creation and reference updates.
7. Generated-artifact cleanup.
8. Validation invocation.
9. Checkpoint retention on failure and acceptance marker on success.

`rollback-layout.ps1` reads the completed-operation journal in reverse. It refuses to overwrite a path created or modified after migration and reports the conflict. It removes generated launchers, restores moved implementations and data, and restores reference files from checkpoint copies. It never invokes `git reset`, deletes named volumes, or replaces user files without matching recorded digests.

`validate-layout.ps1` runs bounded structural and compatibility checks. Long-running chat, development, and production processes are not started interactively by the migration scripts.

## Data Models

### Migration Manifest

```ts
interface LayoutManifest {
  schemaVersion: 1;
  projectRootName: "LoAI";
  retainedRootEntries: string[];
  moves: Array<{
    source: string;
    destination: string;
    kind: "implementation" | "configuration" | "documentation" | "test" | "persistent-data" | "generated-state";
    compatibilityLauncher?: string;
    required: boolean;
  }>;
  cleanupPatterns: string[];
  referenceFiles: string[];
  persistentPaths: string[];
}
```

The actual file is JSON and uses repository-relative forward-slash paths. Validation rejects duplicate sources, duplicate destinations, absolute paths, parent traversal, overlap between retained and moved entries, and cleanup patterns that can match source or persistent paths.

### Migration Checkpoint

```ts
interface MigrationCheckpoint {
  schemaVersion: 1;
  migrationId: string;
  projectRoot: string;
  startedAt: string;
  manifestDigest: string;
  sourceInventory: Array<{
    path: string;
    kind: "file" | "directory";
  }>;
  persistentDigests: Array<{
    path: string;
    sha256: string;
    byteLength: number;
  }>;
  referenceBackups: Array<{
    path: string;
    backupPath: string;
    sha256: string;
  }>;
  operations: MigrationOperation[];
  status: "prepared" | "migrating" | "validation-failed" | "accepted" | "rolled-back";
}
```

### Migration Operation

```ts
interface MigrationOperation {
  sequence: number;
  action: "move" | "create-launcher" | "update-reference" | "delete-generated";
  source?: string;
  destination?: string;
  beforeDigest?: string;
  afterDigest?: string;
  completedAt: string;
}
```

The journal is appended only after an operation succeeds. Rollback processes operations by descending sequence.

## Migration Sequence

The migration is one reviewed change but uses internal phases to prevent a mixed layout:

1. Add and validate the manifest and migration/rollback/validation scripts.
2. Capture source inventory, reference backups, persistent digests, and the checkpoint.
3. Create destination parents without overwriting existing files.
4. Move Python implementation into `src/loai`, convert imports, and install root launchers.
5. Move PowerShell logic into `scripts/windows`, install root forwarding launchers, and retain batch entry points.
6. Move prompt, Modelfile, operational documentation, Python tests, fixtures, and runtime data.
7. Update runtime defaults, Compose paths, package test command, ignore rules, tests, and documentation.
8. Remove only declared generated caches and test temporary directories.
9. Run the Compatibility_Matrix and content-digest comparison.
10. Mark the checkpoint accepted only after all required checks pass. On any failure, stop and print the rollback command.

The sequence does not create parallel implementations. A source implementation is moved before the thin compatibility launcher is created at its old path.

## Error Handling

| Condition | Required behavior |
|---|---|
| New unclassified root entry | Stop preflight and request classification; do not move files. |
| Missing required source | Stop preflight and identify the manifest entry. |
| Destination already exists | Stop before moves; do not merge or overwrite. |
| Source cannot be read | Stop preflight and preserve all paths. |
| Persistent-data digest cannot be computed | Stop before moving Persistent_Data. |
| Move fails mid-migration | Journal only completed operations, stop, and print the rollback command. |
| Launcher creation fails | Stop before reference updates and retain checkpoint. |
| Reference update fails | Stop, retain backups, and print the rollback command. |
| Index absent | Continue without an index move; validate rebuild behavior. |
| Index unreadable or malformed | Preserve the original as unresolved runtime state and require operator choice; do not silently discard it. |
| Generated cache deletion fails | Report the cache; do not fail data integrity checks unless the cache blocks a destination. |
| Compatibility check fails | Return nonzero, name the workflow, retain checkpoint, and print rollback guidance. |
| Rollback destination changed after migration | Stop rollback for that path and report a conflict; do not overwrite newer content. |
| Git metadata unavailable | Continue with manifest/digest safeguards; do not depend on destructive Git commands. |

## Testing Strategy

Property-based testing is not appropriate for this feature. The work consists of a fixed repository migration, path configuration, launch adapters, documentation references, and filesystem side effects. Generated random inputs would not add useful assurance beyond manifest schema tests and representative path cases. The design therefore omits a Correctness Properties section and uses deterministic unit, integration, smoke, and content-integrity checks.

### Manifest and Migration Unit Tests

- Validate the manifest schema, unique source/destination constraints, path containment, retained/moved disjointness, and cleanup exclusions.
- Exercise migration planning against temporary repository fixtures for missing sources, pre-existing destinations, optional missing index, unclassified root entries, and generated caches.
- Verify operation journals append only after success and reverse in exact descending sequence.
- Verify rollback refuses to overwrite post-migration changes.
- Verify digest comparison detects one-byte changes in documents, outputs, prompt, and Modelfile.

### Python Compatibility Tests

- Run the moved Python suite from `tests/python`.
- Verify package-relative imports from `src.loai` and absence of implementation imports from root launchers.
- Invoke root `ask.py`, `chat.py`, `doc_chat.py`, and `init_models.py` with controlled mocks or bounded arguments and compare arguments and exit statuses with direct module invocation.
- Verify Project_Root discovery works when the current working directory is outside the repository.
- Verify runtime defaults point to `runtime` and `config`, while absolute environment overrides retain existing behavior.
- Verify document fixtures, index reuse, missing-index rebuild, saved-output paths, and prompt loading.

### Windows Launcher Tests

- Parse or invoke root PowerShell launchers with test doubles and confirm parameter forwarding to `scripts/windows`.
- Invoke batch launchers in a controlled shell fixture to verify `%~dp0` resolution, question prompting, and pause-on-error branches without requiring Ollama.
- Verify model-build path resolution reads `config/prompts/system.txt` and writes `config/ollama/Modelfile`.
- Verify setup resolves the relocated Modelfile and preserves model arguments.

### Docker and Compose Tests

- Run `docker compose config` and assert existing service names, profiles, health dependencies, restart policies, stdin/TTY flags, volume names, and container targets.
- Assert default host binds resolve to `runtime/docs_to_chat` and `runtime/outputs`.
- Assert `LOAI_*` host path overrides remain supported.
- Assert `init` and `cli` commands resolve through root compatibility launchers under the `/workspace` bind.
- Assert the model and document-index volume identities are unchanged and no test uses `down -v`.
- When Docker is available, run bounded `init`/CLI smoke checks against controlled local services without deleting volumes.

### Node and Web Regression Tests

- Run root TypeScript type checking and available non-watch web suites.
- Verify package scripts still target `web`, `web-tests`, and `web/dist` at unchanged paths.
- Verify only the Python discovery command changes to `tests/python`.
- Verify no organization change adds document-chat behavior to the web client or server.
- Verify planned or present `Dockerfile.web` and web Compose paths remain reachable from the root build context.

### Structural and Content Integrity Tests

- Compare the post-migration root against the retained-entry allowlist plus declared compatibility launchers.
- Verify each migrated implementation has exactly one owner and each root compatibility file is thin.
- Verify no `__pycache__`, `*.pyc`, or `tests/tmp*` entry appears in the move journal.
- Compare pre/post SHA-256 digests and relative names for documents, outputs, prompt, Modelfile, and a valid existing index.
- Verify `.gitignore` ignores runtime outputs/indexes and caches while preserving `.gitkeep` and document source policy.
- Verify `.dockerignore` excludes mutable runtime data and caches without excluding required `src`, `config`, scripts, or root launchers.

### Acceptance Command

A bounded root command invokes `scripts/repository/validate-layout.ps1`. The validator runs structural checks, Python tests, launcher tests, Compose static validation, Node type checking, available non-watch web tests, and content-integrity comparisons. Any required check returns a nonzero result with the failed workflow name. Interactive chat and long-running development servers remain manual commands and are not started by the validator.

## Requirement Traceability

| Requirement | Design coverage |
|---|---|
| 1. Inventory-driven classification | Local Research Findings; Root Inventory and Disposition; Migration Manifest |
| 2. Conventional root and Target_Tree | Design Decisions; Target Tree; Migration Map |
| 3. Python and host compatibility | Python Package and Launchers; Project Root Configuration; Python Compatibility Tests |
| 4. Windows compatibility | Windows Launchers and Implementations; Windows Launcher Tests |
| 5. Runtime/config preservation | Target Tree; Migration Map; Runtime Configuration; Content Integrity Tests |
| 6. Docker/Compose compatibility | Docker Compose; Docker and Compose Tests |
| 7. Node/web compatibility | Spec-ownership boundary; Node and Web Regression Tests |
| 8. Tests/documentation | Test Layout; Migration Map; Testing Strategy |
| 9. Atomic migration/rollback | Migration Tooling; Data Models; Migration Sequence; Error Handling |
| 10. Compatibility validation | Testing Strategy; Acceptance Command |
| 11. Scope control | Overview; Design Decisions; Node/web and regression boundaries |
