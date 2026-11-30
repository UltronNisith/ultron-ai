# Requirements Document

## Introduction

This specification reorganizes the `C:\App\LoAI` repository root by usage while preserving established host, Docker, Node/web, model-build, document-chat, and Windows double-click workflows. The change is structural only. It moves implementation, helper scripts, operational documentation, tests, configuration assets, and runtime data into explicit directories while retaining conventional root files and thin compatibility launchers where existing command paths are part of the user workflow.

The requirements are based on the actual root inventory and reference search performed before this document was created. Generated Python caches and test temporary directories are cleanup targets rather than migration inputs. The existing `web` and `web-tests` structures remain under the ownership of the `web-chat-ui` specification.

## Glossary

- **Repository_Organization**: The complete path migration, compatibility layer, reference updates, validation, and rollback material covered by this specification.
- **Project_Root**: The `C:\App\LoAI` directory.
- **Root_Inventory**: The actual files and directories found directly under the Project_Root before migration.
- **Conventional_Root**: The set of repository-standard files and feature directories that remain directly under the Project_Root.
- **Migration_Map**: The explicit mapping from every affected old path to a new path, compatibility launcher, retained path, or cleanup action.
- **Target_Tree**: The intended repository directory structure after migration.
- **Python_Package**: The `src/loai` package containing the Python implementation modules.
- **Root_Python_Launcher**: A thin Python file at an established Project_Root command path that invokes one Python_Package entry point without duplicating implementation logic.
- **Windows_Launcher**: A root-level batch or PowerShell compatibility entry point used by existing Windows terminal and double-click workflows.
- **Windows_Script_Implementation**: A PowerShell implementation stored under `scripts/windows` and invoked by a Windows_Launcher.
- **Runtime_Data_Tree**: The `runtime` directory containing document input, saved output, and generated document-index state.
- **Model_Config_Tree**: The `config` directory containing the Ollama Modelfile and system prompt.
- **Python_Test_Suite**: The existing Python automated tests and fixtures, relocated under `tests/python`.
- **Web_Tree**: The existing `web` source and generated-output boundary defined by the `web-chat-ui` specification.
- **Web_Test_Tree**: The existing `web-tests` test boundary defined by the `web-chat-ui` specification.
- **Compatibility_Command**: An established command whose user-visible behavior, arguments, exit status, working-directory independence, and data effects remain equivalent after migration.
- **Docker_Compose_Stack**: The services, volumes, mounts, profiles, health behavior, and commands declared by root `compose.yaml`.
- **Persistent_Data**: Existing user documents, saved conversations, generated document indexes, Ollama models, and named-volume contents.
- **Generated_Artifact**: A reproducible cache or temporary value such as `__pycache__`, `*.pyc`, or `tests/tmp*`.
- **Migration_Manifest**: A machine-readable record of planned source, destination, compatibility, and cleanup actions used by migration and rollback tooling.
- **Migration_Checkpoint**: The recorded pre-migration state used to reverse completed file operations when validation fails.
- **Compatibility_Matrix**: The automated set of old and replacement commands, paths, imports, mounts, and data checks that must pass before migration completion.
- **Document_Chat**: The existing local document indexing and retrieval workflow implemented by Python.
- **Web_Chat_UI_Spec**: The existing `.kiro/specs/web-chat-ui` specification and its owned module boundaries.

## Requirements

### Requirement 1: Inventory-Driven Root Classification

**User Story:** As a maintainer, I want every root entry classified from the actual repository, so that the reorganization does not omit files or rely on assumed paths.

#### Acceptance Criteria

1. THE Repository_Organization SHALL record every Root_Inventory entry as retained, migrated, represented by a compatibility launcher, or removed as a Generated_Artifact.
2. THE Migration_Map SHALL identify one disposition for each affected Root_Inventory entry.
3. WHEN a repository reference names an affected path, THE Repository_Organization SHALL identify the owning source, script, test, command, Compose setting, or documentation location before migration.
4. IF an affected path has an unresolved consumer, THEN THE Repository_Organization SHALL keep the affected path unchanged until the consumer has a validated replacement.
5. THE Repository_Organization SHALL exclude Generated_Artifacts from source migration.

### Requirement 2: Conventional Root and Usage-Based Target Tree

**User Story:** As a contributor, I want a conventional root and predictable usage directories, so that I can find implementation, configuration, scripts, documentation, tests, and runtime data quickly.

#### Acceptance Criteria

1. THE Conventional_Root SHALL retain `README.md`, `package.json`, `package-lock.json`, `compose.yaml`, `Dockerfile`, `.gitignore`, `.dockerignore`, root TypeScript configurations, and `vite.config.ts`.
2. THE Conventional_Root SHALL retain `.kiro`, `web`, and `web-tests` at their existing top-level paths.
3. THE Target_Tree SHALL place Python implementation modules under the Python_Package.
4. THE Target_Tree SHALL place Windows_Script_Implementations under `scripts/windows`.
5. THE Target_Tree SHALL place operational documentation under `docs/operations`.
6. THE Target_Tree SHALL place the Python_Test_Suite under `tests/python`.
7. THE Target_Tree SHALL place document input, saved output, and generated index state under the Runtime_Data_Tree.
8. THE Target_Tree SHALL place the Ollama Modelfile and system prompt under the Model_Config_Tree.
9. THE Repository_Organization SHALL define a concise Target_Tree and an explicit Migration_Map before implementation begins.

### Requirement 3: Python Implementation and Host Command Compatibility

**User Story:** As a local Python user, I want organized Python source without losing familiar commands, so that existing host workflows keep working.

#### Acceptance Criteria

1. THE Python_Package SHALL contain the implementations currently owned by `ask.py`, `chat.py`, `doc_chat.py`, `init_models.py`, `ollama_client.py`, and `runtime_config.py`.
2. THE Root_Python_Launcher SHALL preserve `python .\ask.py`, `python .\chat.py`, `python .\doc_chat.py`, and `python .\init_models.py` as Compatibility_Commands.
3. WHEN a Root_Python_Launcher receives command-line arguments, THE Root_Python_Launcher SHALL forward the arguments to the corresponding Python_Package entry point.
4. WHEN a Python entry point resolves repository-owned files, THE Python_Package SHALL resolve the files from the Project_Root rather than from the implementation module directory.
5. THE Python_Package SHALL use package-relative imports for shared Python implementation modules.
6. THE Root_Python_Launcher SHALL contain only entry-point delegation and process-exit translation.
7. IF a Python compatibility command fails, THEN THE Root_Python_Launcher SHALL return the corresponding implementation exit status.
8. THE Repository_Organization SHALL retain the existing standard-library-only Python runtime dependency boundary.

### Requirement 4: Windows and Model-Build Workflow Compatibility

**User Story:** As a Windows user, I want helper implementations grouped without losing double-click entry points, so that setup, chat, ask, and model-build workflows remain familiar.

#### Acceptance Criteria

1. THE Windows_Script_Implementation SHALL contain the operational logic currently implemented by `SETUP.ps1` and `build-my-model.ps1`.
2. THE Windows_Launcher SHALL preserve root `SETUP.ps1`, `build-my-model.ps1`, `START-CHAT.bat`, `START-ASK.bat`, and `build-my-model.bat` entry paths.
3. WHEN a root PowerShell launcher receives named or positional arguments, THE Windows_Launcher SHALL forward the arguments to the corresponding Windows_Script_Implementation.
4. WHEN a Windows launcher starts from a working directory outside the Project_Root, THE Windows_Launcher SHALL resolve implementation and configuration paths from the launcher location.
5. WHEN `START-CHAT.bat` or `START-ASK.bat` is double-clicked, THE Windows_Launcher SHALL preserve the existing prompt, pause-on-error, and Python command behavior.
6. WHEN the model-build workflow runs, THE Windows_Script_Implementation SHALL read the relocated system prompt and write the relocated Modelfile before invoking Ollama.
7. THE Windows_Launcher SHALL contain no duplicated setup or model-build implementation logic.

### Requirement 5: Runtime Data and Configuration Preservation

**User Story:** As a local AI user, I want runtime files grouped without losing existing data, so that document chat, saved chats, prompts, and custom models continue to work.

#### Acceptance Criteria

1. THE Runtime_Data_Tree SHALL contain a document-input directory, a saved-output directory, and a generated-index state directory.
2. WHEN existing `docs_to_chat` content is migrated, THE Repository_Organization SHALL preserve every file byte and relative filename in the document-input directory.
3. WHEN existing `outputs` content is migrated, THE Repository_Organization SHALL preserve every file byte and relative filename in the saved-output directory.
4. WHEN an existing valid `index.json` is migrated, THE Repository_Organization SHALL preserve the index bytes at the configured generated-index path.
5. IF an existing generated index is absent or invalid, THEN THE Document_Chat SHALL rebuild the index through the existing rebuild behavior.
6. WHEN runtime environment overrides are absent, THE Python_Package SHALL default to the Runtime_Data_Tree and Model_Config_Tree paths.
7. WHEN `LOAI_DOCS_DIR`, `LOAI_OUTPUTS_DIR`, `LOAI_INDEX_PATH`, or `LOAI_MODELFILE` is set to an absolute path, THE Python_Package SHALL preserve the existing override semantics.
8. THE Model_Config_Tree SHALL preserve the system prompt bytes and Modelfile behavior.
9. THE Repository_Organization SHALL keep browser conversation persistence separate from the Runtime_Data_Tree.

### Requirement 6: Docker and Compose Compatibility

**User Story:** As a Docker user, I want the repository reorganized without changing container behavior or persistent storage, so that current Docker commands and data remain safe.

#### Acceptance Criteria

1. THE Docker_Compose_Stack SHALL retain the existing `ollama`, `init`, and `cli` service names, profiles, dependencies, health condition, stdin setting, TTY setting, and restart behavior.
2. THE Docker_Compose_Stack SHALL retain the `ollama-models` and `document-index` named-volume identities.
3. THE Docker_Compose_Stack SHALL retain `/root/.ollama`, `/var/lib/loai`, `/data/docs`, `/data/outputs`, and `/workspace` container path semantics.
4. WHEN Docker default host paths are used, THE Docker_Compose_Stack SHALL bind the relocated document-input and saved-output directories to the existing container targets.
5. WHEN `LOAI_PROJECT_ROOT`, `LOAI_DOCS_HOST_PATH`, or `LOAI_OUTPUTS_HOST_PATH` overrides are set, THE Docker_Compose_Stack SHALL preserve the existing override behavior.
6. WHEN the `init` service runs, THE Docker_Compose_Stack SHALL invoke a compatibility entry point that reads the relocated Modelfile.
7. WHEN the `cli` service runs, THE Docker_Compose_Stack SHALL preserve existing `chat.py`, `ask.py`, and `doc_chat.py` command forms.
8. WHEN the Docker_Compose_Stack stops without volume deletion, THE Docker_Compose_Stack SHALL retain Persistent_Data.
9. THE Repository_Organization SHALL preserve the existing Docker build context until all required files remain reachable from the Project_Root context.

### Requirement 7: Node and Web Specification Compatibility

**User Story:** As a web maintainer, I want root cleanup to coexist with the web feature plan, so that repository organization does not undo web module boundaries or commands.

#### Acceptance Criteria

1. THE Repository_Organization SHALL preserve root ownership of package manifests, TypeScript configurations, Vite configuration, Docker entry files, and Compose configuration.
2. THE Repository_Organization SHALL preserve the Web_Tree module structure defined by the Web_Chat_UI_Spec.
3. THE Repository_Organization SHALL preserve the Web_Test_Tree structure defined by the Web_Chat_UI_Spec.
4. WHEN Python test paths move, THE Repository_Organization SHALL update only the Python test path references in Node package commands and web compatibility checks.
5. WHEN runtime or model configuration paths move, THE Repository_Organization SHALL update only affected path references in web, Docker, tests, and documentation.
6. THE Repository_Organization SHALL preserve `web/dist` as the web generated-output boundary.
7. THE Repository_Organization SHALL preserve the web feature boundary that excludes Document_Chat from the browser interface.
8. THE Repository_Organization SHALL add no new application behavior to the Web_Tree.

### Requirement 8: Tests and Operational Documentation

**User Story:** As a maintainer, I want tests and operational guidance aligned with the new structure, so that commands remain discoverable and regressions are detected.

#### Acceptance Criteria

1. WHEN the Python_Test_Suite moves, THE Repository_Organization SHALL update imports, fixture paths, discovery commands, and patch targets to the Python_Package paths.
2. THE Python_Test_Suite SHALL preserve the existing behavioral coverage for ask, chat, document chat, model initialization, Ollama communication, and runtime configuration.
3. WHEN operational documentation moves, THE Repository_Organization SHALL update root README links to the new documentation path.
4. THE Repository_Organization SHALL update documented host, Docker, model-build, prompt-editing, document-input, output, index, and test paths to the Target_Tree.
5. THE Repository_Organization SHALL document both compatibility commands and direct package or implementation commands.
6. THE Repository_Organization SHALL document that the Web_Tree and Web_Test_Tree remain at their established paths.
7. THE Repository_Organization SHALL document Generated_Artifacts as ignored cleanup targets.

### Requirement 9: Atomic Migration and Rollback

**User Story:** As a maintainer, I want an atomic and reversible migration, so that a failed path update cannot leave the repository in a mixed layout.

#### Acceptance Criteria

1. THE Migration_Manifest SHALL record each move, retained root path, compatibility launcher, reference update category, and cleanup target before file operations begin.
2. WHEN migration begins, THE Repository_Organization SHALL create a Migration_Checkpoint without modifying Persistent_Data bytes.
3. WHEN an implementation file moves, THE Repository_Organization SHALL update imports, launchers, tests, scripts, configuration, and documentation in the same migration change.
4. THE Repository_Organization SHALL leave exactly one implementation owner for each migrated Python and PowerShell behavior.
5. THE Repository_Organization SHALL create no temporary compatibility copy containing migrated implementation logic.
6. IF a required migration step fails before validation, THEN THE Repository_Organization SHALL restore moved paths and references from the Migration_Checkpoint.
7. IF compatibility validation fails, THEN THE Repository_Organization SHALL retain the Migration_Checkpoint and provide the exact rollback command sequence.
8. WHEN all required validation succeeds, THE Repository_Organization SHALL remove superseded implementation files and retain only declared compatibility launchers.

### Requirement 10: Compatibility Validation

**User Story:** As a maintainer, I want automated validation across every affected workflow, so that the reorganized tree is accepted only when behavior and data boundaries remain intact.

#### Acceptance Criteria

1. THE Compatibility_Matrix SHALL verify root Python compatibility commands and direct Python_Package entry points with non-interactive arguments or controlled mocks.
2. THE Compatibility_Matrix SHALL verify root PowerShell and batch launcher target resolution without requiring an interactive watch process.
3. THE Compatibility_Matrix SHALL run the relocated Python_Test_Suite through a non-watch command.
4. THE Compatibility_Matrix SHALL run Node type checking and available non-watch web tests through root package commands.
5. THE Compatibility_Matrix SHALL validate Docker Compose configuration, service names, volume names, bind targets, profiles, and command resolution without deleting volumes.
6. THE Compatibility_Matrix SHALL compare pre-migration and post-migration document, output, prompt, and Modelfile content digests.
7. THE Compatibility_Matrix SHALL verify Document_Chat index reuse for a preserved valid index and rebuild behavior for a missing index.
8. THE Compatibility_Matrix SHALL verify Generated_Artifacts are ignored and absent from the Migration_Manifest move set.
9. IF any required compatibility check fails, THEN THE Compatibility_Matrix SHALL return a nonzero status and identify the failed workflow.

### Requirement 11: Repository-Organization Scope Control

**User Story:** As a project owner, I want this work limited to repository organization, so that path cleanup does not introduce unrelated behavior changes.

#### Acceptance Criteria

1. THE Repository_Organization SHALL preserve application input, output, network, model, streaming, indexing, and persistence behavior except for repository path resolution.
2. THE Repository_Organization SHALL add no application feature, protocol, dependency, or user-interface behavior.
3. THE Repository_Organization SHALL preserve the current standard-library-only Python implementation dependency set.
4. THE Repository_Organization SHALL preserve the existing Node dependency set unless a path-validation test requires an already-approved development tool.
5. IF implementation requires a behavior change beyond path resolution or compatibility delegation, THEN THE Repository_Organization SHALL defer the behavior change to a separate specification.
