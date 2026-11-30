# Implementation Plan: Repository Root Organization

## Overview

Implement the repository reorganization as a manifest-driven, reversible migration. First add bounded migration, rollback, and validation tooling. Then move Python implementation, Windows helper logic, model configuration, runtime data, operational documentation, and Python tests into the designed usage directories while installing thin root compatibility launchers. Finally update Compose, package, ignore, web-reference, and documentation paths and run the complete compatibility matrix. Do not redesign application behavior or restructure `web` or `web-tests`.

## Tasks

- [ ] 1. Build manifest-driven migration and rollback tooling
  - Establish the machine-readable path plan, guarded file operations, checkpoint journal, content digests, rollback behavior, and bounded validator before moving repository files.
  - Keep all tooling under `scripts/repository` and prevent path traversal, overwrite, volume deletion, and destructive Git operations.
  - _Requirements: 1.1–1.5, 2.9, 9.1–9.7, 10.6, 10.8, 10.9_

  - [ ] 1.1 Create and validate the layout manifest
    - Create `scripts/repository/layout-manifest.json` from the design migration map, including retained root entries, required and optional moves, root compatibility launchers, reference files, persistent-data paths, and generated cleanup patterns.
    - Add manifest validation for schema version, unique sources/destinations, repository-relative containment, retained/moved disjointness, and cleanup-pattern exclusion of source and persistent data.
    - Fail preflight on an unclassified root entry or unresolved reference instead of guessing a move.
    - _Requirements: 1.1–1.5, 2.9, 9.1, 10.8_

  - [ ] 1.2 Implement migration checkpointing and guarded operations
    - Create `scripts/repository/migrate-layout.ps1` to compare inventory, reject occupied destinations, capture reference backups and SHA-256 digests, create `runtime/state/migrations/<migration-id>`, and journal each successful operation.
    - Implement same-volume moves, launcher creation hooks, reference-update hooks, optional-index handling, and generated-cache cleanup without overwriting files or changing persistent bytes.
    - Stop at the first failed operation, return nonzero, retain the checkpoint, and print the exact rollback command.
    - _Requirements: 5.2–5.5, 8.7, 9.1–9.3, 9.6, 9.7, 10.6, 10.8, 10.9_

  - [ ] 1.3 Implement conflict-safe rollback and layout validation
    - Create `scripts/repository/rollback-layout.ps1` to reverse the completed operation journal, restore reference backups, remove generated launchers, and refuse to overwrite post-migration changes.
    - Create `scripts/repository/validate-layout.ps1` to verify the root allowlist, required destinations, thin launchers, unique implementation ownership, persistent-data digests, generated-artifact exclusions, and named workflow checks.
    - Do not invoke `git reset`, delete named volumes, use recursive force deletion on user data, or start long-running processes.
    - _Requirements: 9.4–9.8, 10.1–10.9_

  - [ ]* 1.4 Add migration-tool unit tests with temporary repository fixtures
    - Test manifest rejection, unclassified entries, missing sources, occupied destinations, optional missing index, journal append order, partial failure, exact reverse order, changed-destination rollback refusal, digest mismatch, and cleanup exclusions.
    - Use temporary fixtures only; do not run the migration against the live Project_Root from unit tests.
    - _Requirements: 1.1–1.5, 5.2–5.5, 9.1–9.8, 10.6, 10.8, 10.9_

- [ ] 2. Migrate Python implementation into `src/loai`
  - Move all Python behavior into one package, convert internal imports, centralize Project_Root-based path defaults, and preserve root script commands with thin launchers.
  - Preserve public behavior, command arguments, exit status, standard-library-only dependencies, and Docker invocation compatibility.
  - _Requirements: 2.3, 3.1–3.8, 5.6, 5.7, 6.6, 6.7, 11.1–11.3_

  - [ ] 2.1 Create the package and move shared Python modules
    - Create `src/loai/__init__.py` and move `ollama_client.py` and `runtime_config.py` into `src/loai` through the manifest operation.
    - Update implementation imports to package-relative imports and set Project_Root discovery from the package location.
    - Preserve existing classes, functions, error types, network behavior, and standard-library-only dependency boundary.
    - _Requirements: 3.1, 3.4, 3.5, 3.8, 11.1, 11.3_

  - [ ] 2.2 Move Python command implementations and update repository-owned paths
    - Move the implementations from root `ask.py`, `chat.py`, `doc_chat.py`, and `init_models.py` into `src/loai` without changing command behavior.
    - Add `system_prompt` to runtime configuration and update ask/chat to load `config/prompts/system.txt` through configuration rather than module-relative paths.
    - Change host defaults to `runtime/docs_to_chat`, `runtime/outputs`, `runtime/state/index.json`, and `config/ollama/Modelfile` while retaining all existing absolute environment overrides.
    - _Requirements: 3.1, 3.4, 3.5, 5.1, 5.5–5.8, 11.1–11.3_

  - [ ] 2.3 Install thin root Python compatibility launchers
    - Recreate root `ask.py`, `chat.py`, `doc_chat.py`, and `init_models.py` as delegation-only launchers to `src.loai` entry points.
    - Forward command-line arguments naturally, preserve implementation exit codes, and keep launchers free of model, network, persistence, indexing, and path-default logic.
    - Verify launchers work when the current working directory is outside the Project_Root.
    - _Requirements: 3.2, 3.3, 3.6, 3.7, 6.6, 6.7_

  - [ ]* 2.4 Add Python package and launcher compatibility tests
    - Test package-relative imports, Project_Root discovery, direct module invocation, root launcher argument forwarding, exit-status translation, prompt loading, runtime defaults, and absolute environment overrides.
    - Compare root compatibility commands with direct package entry points using controlled mocks and bounded inputs.
    - _Requirements: 3.2–3.8, 5.6–5.8, 10.1, 11.1–11.3_

- [ ] 3. Migrate Windows helper logic and model configuration
  - Move PowerShell implementation into `scripts/windows`, move prompt/Modelfile inputs into `config`, and preserve established root PowerShell and batch entry paths.
  - Keep batch prompt and pause behavior intact and avoid duplicate setup or model-build logic.
  - _Requirements: 2.4, 2.8, 4.1–4.7, 5.8, 8.4, 11.1, 11.2_

  - [ ] 3.1 Move model configuration with byte verification
    - Move `prompts/system.txt` to `config/prompts/system.txt` and `Modelfile` to `config/ollama/Modelfile` using manifest operations.
    - Record and compare pre/post digests, preserve prompt and initial Modelfile bytes, and make the relocated Modelfile the only model-build output.
    - _Requirements: 2.8, 5.8, 9.3, 10.6_

  - [ ] 3.2 Move PowerShell implementations and resolve Project_Root explicitly
    - Move setup logic to `scripts/windows/setup.ps1` and model-build logic to `scripts/windows/build-my-model.ps1`.
    - Resolve Project_Root from `scripts/windows`, update prompt and Modelfile paths, and preserve model arguments, Ollama commands, setup order, failure handling, and status output.
    - _Requirements: 4.1, 4.4, 4.6, 11.1, 11.2_

  - [ ] 3.3 Install root PowerShell launchers and preserve batch workflows
    - Recreate root `SETUP.ps1` and `build-my-model.ps1` as forwarding-only launchers with the existing parameter contracts.
    - Retain root `START-CHAT.bat`, `START-ASK.bat`, and `build-my-model.bat`; update delegation only where required and preserve `%~dp0`, question prompting, double-click behavior, and pause-on-error branches.
    - _Requirements: 4.2–4.5, 4.7_

  - [ ]* 3.4 Add bounded Windows launcher and model-path tests
    - Test root PowerShell parameter forwarding, outside-root invocation, batch target resolution, question branches, pause-on-error branches, relocated prompt reads, and relocated Modelfile writes with command doubles.
    - Do not install Ollama, pull models, or start an interactive process from automated tests.
    - _Requirements: 4.2–4.7, 10.2_

- [ ] 4. Migrate runtime data, Python tests, and operational documentation
  - Move host documents, saved outputs, generated index state, Python tests, fixtures, and the operational guide into their usage directories while preserving content and test behavior.
  - Exclude caches and temporary test directories from migration.
  - _Requirements: 2.5–2.8, 5.1–5.5, 8.1–8.7, 10.3, 10.6–10.8_

  - [ ] 4.1 Move runtime data and generated state without content loss
    - Move `docs_to_chat` to `runtime/docs_to_chat` and `outputs` to `runtime/outputs`, preserving relative names, `.gitkeep`, documents, and saved conversation bytes.
    - Move readable root `index.json` to `runtime/state/index.json` when present; preserve an unreadable or malformed index for operator resolution instead of deleting it.
    - Compare manifest checkpoint digests and verify valid-index reuse plus missing-index rebuild behavior.
    - _Requirements: 5.1–5.5, 9.2, 10.6, 10.7_

  - [ ] 4.2 Move the Python suite and update imports, patches, and fixtures
    - Move `tests/test_*.py` and `tests/fixtures` to `tests/python`, preserving fixture-relative structure.
    - Update imports to `src.loai`, package-qualify mock patch targets, update `RuntimeConfig` test construction for the prompt path, and retain existing behavioral assertions.
    - Update Python discovery to `python -m unittest discover -s tests/python -p "test_*.py"`.
    - _Requirements: 2.6, 8.1, 8.2, 10.3_

  - [ ] 4.3 Move the operational guide and correct repository path references
    - Move `LOCAL-AI-OFFLINE-SETUP.md` to `docs/operations/LOCAL-AI-OFFLINE-SETUP.md`.
    - Update executable examples, prompt, Modelfile, document input, output, index, test, and Project_Root tree references without changing application guidance beyond path organization.
    - Update `runtime/docs_to_chat/WELCOME.md` to use both the root compatibility command and the direct package command.
    - _Requirements: 2.5, 8.3–8.6, 11.1, 11.2_

  - [ ] 4.4 Remove generated caches and temporary test directories safely
    - Remove root/test `__pycache__`, `*.pyc`, and `tests/tmp*` entries only through declared cleanup patterns after confirming no pattern matches source, fixtures, runtime documents, outputs, or migration checkpoints.
    - Update validation to fail when a Generated_Artifact appears in the move journal.
    - _Requirements: 1.5, 8.7, 10.8_

  - [ ]* 4.5 Run relocated Python regression and data-integrity tests
    - Run the relocated test suite non-interactively and verify ask, chat, document chat, model initialization, Ollama client, runtime configuration, fixture access, index reuse/rebuild, and saved-output behavior.
    - Compare pre/post persistent-data and model-configuration digests and report any mismatch by repository-relative path.
    - _Requirements: 5.2–5.8, 8.1, 8.2, 10.3, 10.6, 10.7, 10.9_

- [ ] 5. Checkpoint - verify source, launcher, and data migration
  - Ensure all tests pass, ask the user if questions arise.
  - Confirm each migrated behavior has one implementation owner, root compatibility commands resolve, and persistent-data digests match before changing Docker or package references.
  - _Requirements: 3.1–3.8, 4.1–4.7, 5.1–5.9, 9.1–9.8, 10.1–10.9_

- [ ] 6. Update Compose, package, ignore, and web-adjacent references
  - Apply only path changes required by the new tree while preserving Docker services, volumes, mounts, Node/web structure, package ownership, and web feature boundaries.
  - Do not move or redesign `web`, `web-tests`, TypeScript configuration, Vite configuration, or root package files.
  - _Requirements: 2.1, 2.2, 6.1–6.9, 7.1–7.8, 10.4, 10.5, 11.1–11.5_

  - [ ] 6.1 Update Compose paths without changing container semantics
    - Change default host binds to `./runtime/docs_to_chat` and `./runtime/outputs` and set `LOAI_MODELFILE` to `/workspace/config/ollama/Modelfile`.
    - Retain service names, profiles, Ollama health dependency, root build context, `/workspace`, `/data/docs`, `/data/outputs`, `/var/lib/loai/index.json`, stdin/TTY, restart behavior, override variables, and named-volume identities.
    - Keep `init_models.py`, `chat.py`, `ask.py`, and `doc_chat.py` command forms resolving through root compatibility launchers.
    - _Requirements: 6.1–6.9_

  - [ ] 6.2 Update package commands while preserving web-owned paths
    - Change only Python discovery references in root package scripts from `tests` to `tests/python`.
    - Preserve `web`, `web-tests`, `web/dist`, root TypeScript/Vite configuration, and all web module boundaries from the `web-chat-ui` specification.
    - Update present web smoke/compatibility references only when they name relocated Python, runtime, prompt, or Modelfile paths; add no web document-chat behavior.
    - _Requirements: 7.1–7.8, 10.4, 11.1–11.5_

  - [ ] 6.3 Update ignore rules for relocated runtime and generated paths
    - Update `.gitignore` for `runtime/state/index.json`, mutable `runtime/outputs` content, Python caches, and test temporary directories while retaining required `.gitkeep` and document-source behavior.
    - Update `.dockerignore` to exclude mutable runtime documents, outputs, indexes, caches, and migration checkpoints while keeping `src`, `config`, root launchers, and required Windows/repository scripts available to the root build context.
    - _Requirements: 1.5, 6.9, 8.7, 10.8_

  - [ ]* 6.4 Add Compose and web-boundary regression checks
    - Parse `docker compose config` and assert existing services, profiles, health dependencies, restart behavior, stdin/TTY, container targets, host defaults, override variables, named volumes, and compatibility command resolution.
    - Assert package commands and imports keep `web` and `web-tests` unchanged, Python discovery targets `tests/python`, and no browser/server module gains Document_Chat behavior.
    - _Requirements: 6.1–6.9, 7.1–7.8, 10.4, 10.5_

- [ ] 7. Complete root documentation and compatibility validation
  - Align the root README with the new tree and run one bounded validation command across structure, launchers, Python, Compose, Node/web, and data integrity.
  - Retain rollback material until all required checks pass.
  - _Requirements: 8.3–8.7, 9.6–9.8, 10.1–10.9, 11.1–11.5_

  - [ ] 7.1 Update the root README for the organized layout
    - Link to `docs/operations/LOCAL-AI-OFFLINE-SETUP.md`, identify the new prompt, Modelfile, document-input, output, and index paths, and explain that root launchers remain stable compatibility interfaces.
    - Document direct package and implementation commands, relocated Python test discovery, unchanged root Node/web commands, unchanged Docker volume behavior, cache cleanup, and rollback invocation.
    - Preserve document chat as a Python-only workflow and make no application behavior claims beyond existing functionality.
    - _Requirements: 8.3–8.7, 9.7, 11.1, 11.2_

  - [ ] 7.2 Wire the complete non-watch compatibility matrix
    - Extend `scripts/repository/validate-layout.ps1` to run structural checks, thin-launcher checks, root/direct Python command checks, relocated Python tests, bounded Windows launcher checks, `docker compose config`, root Node type checking, and available non-watch web suites.
    - Compare checkpoint digests for documents, outputs, prompt, Modelfile, and a preserved valid index; identify each failed workflow and return nonzero.
    - Skip only explicitly unavailable optional environments with a named result; do not silently pass a required check.
    - _Requirements: 9.7, 10.1–10.9_

  - [ ]* 7.3 Add end-to-end migration and rollback integration tests
    - Apply the manifest to a complete temporary repository fixture, validate the Target_Tree and compatibility commands, inject a post-migration conflict, verify conflict-safe rollback, then verify clean rollback restores exact paths and digests.
    - Include fixture representations of root Python commands, PowerShell/batch launchers, runtime documents/outputs/index, Compose paths, package Python discovery, web-owned directories, caches, and test temporaries.
    - _Requirements: 1.1–1.5, 6.1–6.9, 7.1–7.8, 9.1–9.8, 10.1–10.9_

- [ ] 8. Final checkpoint - accept or roll back the repository organization
  - Ensure all tests pass, ask the user if questions arise.
  - Run the bounded validator, inspect named optional-environment results, verify no implementation duplicates or unclassified root entries remain, and mark the checkpoint accepted only when all required checks pass.
  - If a required check fails, retain the checkpoint and execute or report the exact conflict-safe rollback command before further changes.
  - _Requirements: 1.1–1.5, 2.1–2.9, 3.1–3.8, 4.1–4.7, 5.1–5.9, 6.1–6.9, 7.1–7.8, 8.1–8.7, 9.1–9.8, 10.1–10.9, 11.1–11.5_

## Notes

- Tasks marked with `*` are optional automated test tasks. Core migration, rollback, validation, and compatibility work is not optional.
- The design omits property-based tests because this is a fixed filesystem/configuration migration with side effects rather than variable business logic.
- The migration must not start long-running development servers, interactive chat processes, or build watchers. All automated commands must be bounded and non-watch.
- `web` and `web-tests` retain their existing `web-chat-ui` structure. Only references to relocated Python tests, runtime data, prompt, or Modelfile paths may change.
- Root Python, PowerShell, and batch launchers are declared compatibility interfaces, not duplicate implementations.
- Docker named volumes and container targets must not be renamed, deleted, or recreated as part of repository organization.

## Task Dependency Graph

```json
{
  "waves": [
    { "id": 0, "tasks": ["1.1"] },
    { "id": 1, "tasks": ["1.2"] },
    { "id": 2, "tasks": ["1.3"] },
    { "id": 3, "tasks": ["1.4"] },
    { "id": 4, "tasks": ["2.1"] },
    { "id": 5, "tasks": ["2.2"] },
    { "id": 6, "tasks": ["2.3"] },
    { "id": 7, "tasks": ["2.4"] },
    { "id": 8, "tasks": ["3.1"] },
    { "id": 9, "tasks": ["3.2"] },
    { "id": 10, "tasks": ["3.3"] },
    { "id": 11, "tasks": ["3.4"] },
    { "id": 12, "tasks": ["4.1"] },
    { "id": 13, "tasks": ["4.2"] },
    { "id": 14, "tasks": ["4.3"] },
    { "id": 15, "tasks": ["4.4"] },
    { "id": 16, "tasks": ["4.5"] },
    { "id": 17, "tasks": ["5"] },
    { "id": 18, "tasks": ["6.1"] },
    { "id": 19, "tasks": ["6.2"] },
    { "id": 20, "tasks": ["6.3"] },
    { "id": 21, "tasks": ["6.4"] },
    { "id": 22, "tasks": ["7.1"] },
    { "id": 23, "tasks": ["7.2"] },
    { "id": 24, "tasks": ["7.3"] },
    { "id": 25, "tasks": ["8"] }
  ]
}
```
