# Teddy Local AI

A private, offline assistant powered by Ollama. Chat requests stay on this PC and use only Python's standard library.

## Machine-specific choice

This PC has about **12 GB RAM**, so the setup uses `llama3.2:3b` rather than the guide's 16 GB recommendation, `llama3.1:8b`. It also uses a 4096-token context to keep memory use comfortable. The `nomic-embed-text` model handles document search.

## One-time setup

Open PowerShell in this folder and run:

```powershell
powershell -ExecutionPolicy Bypass -File .\SETUP.ps1
```

The script installs Ollama when needed, downloads `llama3.2:3b` and `nomic-embed-text`, creates `teddy-local`, and checks the local API. Internet is only needed for this command's downloads.

## Chat

Double-click `START-CHAT.bat`, or run:

```powershell
python .\chat.py
python .\chat.py --model teddy-local
```

Edit `prompts\system.txt`, then run `build-my-model.bat` whenever you want to rebuild your custom `teddy-local` assistant.

Commands inside chat:

- `/model teddy-local` switches models.
- `/save` writes the conversation to `outputs`.
- `/clear` clears the current conversation.
- `/bye` exits.

Ask one question from the terminal:

```powershell
python .\ask.py "Explain AWS VPC in five lines"
python .\ask.py --model teddy-local "Write a short leave request"
```

## Chat with documents

Place `.txt` or `.md` files in `docs_to_chat`, then run:

```powershell
python .\doc_chat.py
```

The script builds `index.json` locally. It automatically rebuilds the index when documents change. Use `--rebuild` to force a rebuild.

## Offline check

After setup, disconnect the internet and run:

```powershell
python .\ask.py "Reply with: offline works"
```

No account or API key is required. Models are normally stored in `%USERPROFILE%\.ollama\models`.

## Optional additions

The full `LOCAL-AI-OFFLINE-SETUP.md` guide covers Open WebUI, VS Code Continue, model backups, firewall blocking, and performance tuning. These are optional and are not required for the local scripts.

## Docker Mode (optional)

Docker Mode runs Ollama and the same Python tools in containers. The Host Mode setup and commands above remain available; Docker is an optional alternative.

### Start and initialize

Open PowerShell in the Project Root (the folder containing `compose.yaml`, normally `C:\App\LoAI`) and run:

```powershell
docker compose up -d ollama
docker compose run --rm init
```

The first command starts only Ollama. It publishes the API at `http://127.0.0.1:11434` for programs on this PC; the port is not published on non-loopback network interfaces. Docker tools reach Ollama through the private Compose network instead.

Initialization is explicit and can take several minutes on the first run. It needs an internet connection to download the Python and Ollama images when absent and to download `llama3.2:3b` and `nomic-embed-text`. It then creates `teddy-local` and verifies all three models. After successful initialization, normal use does not require initialization on every startup. You can safely rerun the same initialization command after changing `Modelfile`, when a model is missing, or after an interrupted download.

### Run the tools

Start interactive chat, optionally selecting a model:

```powershell
docker compose run --rm cli chat.py
docker compose run --rm cli chat.py --model teddy-local
```

Ask one question, optionally selecting a model:

```powershell
docker compose run --rm cli ask.py "Explain AWS VPC in five lines"
docker compose run --rm cli ask.py --model teddy-local "Write a short leave request"
```

PowerShell quotes are required around a multi-word question so the entire question is passed to `ask.py` as one argument. Use double quotes when you want PowerShell to expand variables inside the question, or single quotes for literal text.

Start document chat, with optional rebuild and model arguments:

```powershell
docker compose run --rm cli doc_chat.py
docker compose run --rm cli doc_chat.py --rebuild
docker compose run --rm cli doc_chat.py --rebuild --model teddy-local --embed-model nomic-embed-text
```

`chat.py` and `doc_chat.py` are interactive. `docker compose run` attaches standard input and allocates a terminal by default, so run these commands in an interactive PowerShell window and do not add `-T`.

### Storage and host folders

Docker stores downloaded and custom models in the `ollama-models` named volume. It stores the Docker document index separately in the `document-index` named volume. Both survive container replacement and the normal stop command below, so initialized models and an unchanged document index can be reused.

The Project Root folders are bind-mounted into the CLI container:

- `docs_to_chat` is mounted read-only. Add or update `.txt` and `.md` files there; document chat detects the changes and rebuilds its Docker index when needed.
- `outputs` is mounted read/write. Conversations saved with `/save` appear in the host `outputs` folder.

Docker Mode does not replace Host Mode's Project Root `index.json`; its index remains in the Docker named volume.

Compose handles a Project Root path containing spaces when commands are run from that root. To use explicit host paths, set quoted PowerShell environment variables before a Compose command:

```powershell
$env:LOAI_PROJECT_ROOT = "C:\Path With Spaces\LoAI"
$env:LOAI_DOCS_HOST_PATH = "C:\Path With Spaces\LoAI\docs_to_chat"
$env:LOAI_OUTPUTS_HOST_PATH = "C:\Path With Spaces\LoAI\outputs"
docker compose run --rm cli doc_chat.py
```

Set all three variables when relocating the whole project so source, documents, and outputs point to the same copy. Docker Desktop must have access to the selected drive. Remove an override for the current PowerShell session with, for example, `Remove-Item Env:LOAI_PROJECT_ROOT`.

### Status, logs, failures, and shutdown

Inspect service state and Ollama logs from the Project Root:

```powershell
docker compose ps
docker compose logs ollama
docker compose logs --follow ollama
```

Press `Ctrl+C` to stop following logs; this does not stop Ollama. Initialization and tool errors return a nonzero exit status and print the failed operation to the terminal. A failed command does not automatically tear down the stack, so leave it running while you use `docker compose ps` and `docker compose logs ollama`. Output from a one-shot `run --rm` tool remains in its PowerShell terminal even though that tool container is removed.

Stop the stack without deleting model or index data:

```powershell
docker compose down
```

Do not add `-v` or `--volumes` unless you intentionally want to delete the persistent model and document-index volumes. Normal shutdown retains the named volumes; the bind-mounted `docs_to_chat` and `outputs` folders always remain in the Project Root.