# Requirements Document

## Introduction

The Dockerized Local AI feature provides a Docker Compose deployment for the existing Teddy Local AI project. The deployment runs Ollama and the existing Python command-line tools in containers, prepares the required models through an explicit initialization workflow, preserves model and document-index data between container lifecycles, limits Ollama network access to the local computer, and keeps the existing host-based Python workflows usable without Docker.

## Glossary

- **Dockerized_Local_AI_System**: The complete containerized feature that coordinates Ollama, model initialization, storage, networking, and the Python command-line tools.
- **Docker_Compose_Stack**: The Docker Compose project defined in the Project_Root for the Dockerized_Local_AI_System.
- **Ollama_Service**: The containerized Ollama API and model runtime managed by the Docker_Compose_Stack.
- **Python_CLI_Service**: The container environment that runs the existing chat.py, ask.py, and doc_chat.py tools.
- **Initialization_Workflow**: The explicit, operator-triggered, one-time preparation process that downloads required models, creates the custom model, and verifies operational readiness.
- **Readiness_Check**: A verification that the Ollama_Service accepts API requests and exposes llama3.2:3b, nomic-embed-text, and teddy-local.
- **Model_Volume**: A Docker named volume that stores Ollama model data across container replacement and Docker_Compose_Stack shutdowns.
- **Document_Index_Volume**: Persistent container storage dedicated to the document index and distinct from the Model_Volume, Docs_Bind_Mount, and Outputs_Bind_Mount.
- **Docs_Bind_Mount**: A bind mount that maps the Project_Root docs_to_chat directory into the Python_CLI_Service.
- **Outputs_Bind_Mount**: A bind mount that maps the Project_Root outputs directory into the Python_CLI_Service.
- **Document_Index**: The generated embedding index used by doc_chat.py to search local .txt and .md documents.
- **Project_Root**: The C:\App\LoAI directory containing the existing Teddy Local AI project.
- **Host_Mode**: Execution of the Python command-line tools directly from the Project_Root without a containerized Python runtime.
- **Docker_Mode**: Execution of the Python command-line tools through the Docker_Compose_Stack.
- **Chat_Workflow**: The interactive terminal workflow provided by chat.py.
- **Ask_Workflow**: The single-question terminal workflow provided by ask.py.
- **Document_Chat_Workflow**: The document-grounded interactive terminal workflow provided by doc_chat.py.
- **Localhost_Interface**: The loopback network interface of the host computer, represented by 127.0.0.1 or localhost.
- **PowerShell_Command**: A non-interactive command line that an operator can execute in PowerShell from the Project_Root.
- **Required_Base_Model**: The llama3.2:3b Ollama model.
- **Required_Embedding_Model**: The nomic-embed-text Ollama model.
- **Custom_Model**: The teddy-local Ollama model built from the Project_Root Modelfile and system prompt configuration.

## Requirements

### Requirement 1: Docker Compose Stack

**User Story:** As a local AI operator, I want one Docker Compose stack for Ollama and the existing Python tools, so that I can run the project without installing the Python tools or Ollama directly on the host.

#### Acceptance Criteria

1. THE Docker_Compose_Stack SHALL define the Ollama_Service and the Python_CLI_Service.
2. WHEN an operator starts the Docker_Compose_Stack, THE Dockerized_Local_AI_System SHALL start the Ollama_Service before a Python command-line tool requires the Ollama API.
3. WHEN the Ollama_Service passes the container health check, THE Dockerized_Local_AI_System SHALL report the Ollama_Service as healthy.
4. IF the Ollama_Service is unavailable, THEN THE Python_CLI_Service SHALL return a nonzero exit status with an error message that identifies the Ollama connection failure.
5. THE Python_CLI_Service SHALL run chat.py, ask.py, and doc_chat.py from the Project_Root source files.

### Requirement 2: Explicit Initialization

**User Story:** As a local AI operator, I want an explicit initialization workflow, so that all required models are prepared and checked before normal use.

#### Acceptance Criteria

1. WHEN an operator invokes the Initialization_Workflow, THE Dockerized_Local_AI_System SHALL wait for the Ollama_Service API to accept requests before starting model preparation.
2. WHEN the Ollama_Service API accepts requests, THE Initialization_Workflow SHALL pull the Required_Base_Model.
3. WHEN the Required_Base_Model is available, THE Initialization_Workflow SHALL pull the Required_Embedding_Model.
4. WHEN the Required_Base_Model is available, THE Initialization_Workflow SHALL build the Custom_Model from the Project_Root model configuration.
5. WHEN model preparation completes, THE Initialization_Workflow SHALL execute the Readiness_Check.
6. WHEN the Readiness_Check confirms API access and availability of the Required_Base_Model, Required_Embedding_Model, and Custom_Model, THE Initialization_Workflow SHALL return a zero exit status.
7. IF any download, model build, API request, or model availability check fails, THEN THE Initialization_Workflow SHALL return a nonzero exit status with the failed operation and model name.
8. WHEN the Initialization_Workflow returns a zero exit status, THE Dockerized_Local_AI_System SHALL support subsequent Docker_Mode workflows without repeating the Initialization_Workflow.

### Requirement 3: Persistent Models and Project Data

**User Story:** As a local AI operator, I want model, document, output, and index data to persist in appropriate locations, so that container replacement does not discard costly downloads or user data.

#### Acceptance Criteria

1. THE Docker_Compose_Stack SHALL store Ollama model data in the Model_Volume.
2. WHEN the Docker_Compose_Stack is stopped and recreated without deleting named volumes, THE Ollama_Service SHALL retain the Required_Base_Model, Required_Embedding_Model, and Custom_Model.
3. THE Docker_Compose_Stack SHALL expose the Project_Root docs_to_chat directory to the Python_CLI_Service through the Docs_Bind_Mount.
4. THE Docker_Compose_Stack SHALL expose the Project_Root outputs directory to the Python_CLI_Service through the Outputs_Bind_Mount.
5. WHEN a file is added to or modified in the Project_Root docs_to_chat directory, THE Document_Chat_Workflow SHALL read the corresponding file through the Docs_Bind_Mount.
6. WHEN the Chat_Workflow saves a conversation in Docker_Mode, THE Dockerized_Local_AI_System SHALL write the conversation file to the Project_Root outputs directory through the Outputs_Bind_Mount.
7. THE Docker_Compose_Stack SHALL store the Docker_Mode Document_Index in the Document_Index_Volume.
8. WHEN the Python_CLI_Service is replaced without deleting persistent storage, THE Document_Chat_Workflow SHALL retain the Docker_Mode Document_Index.

### Requirement 4: Localhost-Only Ollama Access

**User Story:** As a local AI operator, I want Ollama exposed only on the local computer, so that remote network hosts cannot connect to the Ollama API through the published port.

#### Acceptance Criteria

1. THE Docker_Compose_Stack SHALL publish the Ollama_Service API port on the Localhost_Interface.
2. WHEN a process on the host connects to localhost port 11434, THE Dockerized_Local_AI_System SHALL route the connection to the Ollama_Service API port.
3. IF a remote network host attempts to connect through a non-loopback host interface, THEN THE Docker_Compose_Stack SHALL reject access to the published Ollama_Service API port.
4. WHILE a Python command-line tool runs in Docker_Mode, THE Python_CLI_Service SHALL connect to the Ollama_Service through the Docker_Compose_Stack internal network.

### Requirement 5: Containerized Terminal Workflows

**User Story:** As a local AI operator, I want terminal commands for each existing Python tool, so that Docker Mode preserves the current chat, question, and document-chat workflows.

#### Acceptance Criteria

1. WHEN an operator invokes the Docker_Mode Chat_Workflow, THE Python_CLI_Service SHALL start chat.py with an interactive terminal.
2. WHEN an operator supplies a model argument to the Docker_Mode Chat_Workflow, THE Python_CLI_Service SHALL pass the model argument to chat.py.
3. WHEN an operator invokes the Docker_Mode Ask_Workflow with a question, THE Python_CLI_Service SHALL pass the complete question and optional model argument to ask.py.
4. WHEN ask.py receives a successful Ollama response in Docker_Mode, THE Python_CLI_Service SHALL print the response in the invoking terminal.
5. WHEN an operator invokes the Docker_Mode Document_Chat_Workflow, THE Python_CLI_Service SHALL start doc_chat.py with an interactive terminal.
6. WHEN an operator supplies rebuild, chat-model, or embedding-model arguments to the Docker_Mode Document_Chat_Workflow, THE Python_CLI_Service SHALL pass the supplied arguments to doc_chat.py.
7. WHEN doc_chat.py detects a missing, stale, or explicitly requested Document_Index in Docker_Mode, THE Document_Chat_Workflow SHALL generate the Document_Index in the Document_Index_Volume.

### Requirement 6: PowerShell Operator Commands

**User Story:** As a Windows operator, I want simple PowerShell commands, so that I can initialize and use the Docker Compose stack from the project directory.

#### Acceptance Criteria

1. THE Dockerized_Local_AI_System SHALL document one PowerShell_Command for starting the Docker_Compose_Stack.
2. THE Dockerized_Local_AI_System SHALL document one PowerShell_Command for invoking the Initialization_Workflow.
3. THE Dockerized_Local_AI_System SHALL document one PowerShell_Command for each of the Chat_Workflow, Ask_Workflow, and Document_Chat_Workflow in Docker_Mode.
4. THE Dockerized_Local_AI_System SHALL document one PowerShell_Command for stopping the Docker_Compose_Stack without deleting the Model_Volume or Document_Index_Volume.
5. WHEN an operator executes a documented PowerShell_Command from the Project_Root, THE Dockerized_Local_AI_System SHALL require no shell script language other than PowerShell and Docker Compose command syntax.
6. IF a documented PowerShell_Command fails, THEN THE Dockerized_Local_AI_System SHALL return a nonzero exit status and retain the Docker_Compose_Stack logs for diagnosis.

### Requirement 7: Host-Mode Compatibility

**User Story:** As an existing Teddy Local AI user, I want the current non-Docker workflows to remain usable, so that Docker adoption remains optional.

#### Acceptance Criteria

1. WHILE the project runs in Host_Mode, THE Chat_Workflow SHALL remain invocable as python .\chat.py with the existing optional model argument.
2. WHILE the project runs in Host_Mode, THE Ask_Workflow SHALL remain invocable as python .\ask.py with the existing question and optional model argument.
3. WHILE the project runs in Host_Mode, THE Document_Chat_Workflow SHALL remain invocable as python .\doc_chat.py with the existing rebuild, chat-model, and embedding-model arguments.
4. WHILE the project runs in Host_Mode, THE Python command-line tools SHALL use localhost port 11434 as the default Ollama API endpoint.
5. WHEN a Host_Mode Chat_Workflow saves a conversation, THE Chat_Workflow SHALL write the conversation file under the Project_Root outputs directory.
6. WHEN a Host_Mode Document_Chat_Workflow builds a Document_Index, THE Document_Chat_Workflow SHALL preserve the existing Project_Root index file behavior.
7. THE Python command-line tools SHALL use only Python standard-library dependencies in Host_Mode.
8. THE Dockerized_Local_AI_System SHALL preserve the existing host setup scripts, batch launchers, prompt files, Modelfile, docs_to_chat content, and outputs content.
