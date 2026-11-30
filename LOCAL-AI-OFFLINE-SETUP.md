# Local AI on Your Own PC — Fully Offline Setup Guide

**For:** Saha · Windows PC · No internet needed after the one-time download
**Stack:** Ollama (model runner) + open-weight LLM + a small Python project you own
**Result:** A private ChatGPT-style assistant on `localhost` that works in airplane mode — chat, coding help, summarising your own documents, and a base you can later connect to your desktop Teddy voice assistant.

> **The one honest rule:** You need internet **once** — to download the installer and the model files (5–10 GB). After Step 5, everything runs 100% offline, forever. No account, no API key, no subscription, nothing leaves your PC.

---

## 0. How this works (30-second picture)

```
You ──► chat.py / browser UI ──► Ollama (http://localhost:11434) ──► Model file on your disk
              ▲                                                          (e.g. Llama 3.1 8B)
              └──────────── everything stays on your PC ────────────────┘
```

- **Ollama** = the engine. It loads a model into RAM/GPU and answers over a local API.
- **Model** = the brain. A single file (`.gguf`, quantised) stored in `%USERPROFILE%\.ollama\models`.
- **Your project** = the thin layer you control: chat script, system prompt, your documents.

---

## 1. Check your PC first (5 minutes)

Press `Win + R`, type `dxdiag`, check **Memory** and **Display** (GPU + VRAM). Or in PowerShell:

```powershell
systeminfo | findstr "Total Physical Memory"
wmic path win32_VideoController get name,AdapterRAM
```

### Pick your model by RAM — don't overshoot

| Your RAM | Recommended main model | Size on disk | Speed feel | Good for |
|---|---|---|---|---|
| 8 GB | `llama3.2:3b` or `phi3:mini` | ~2–2.4 GB | Fast | Quick Q&A, summaries |
| **16 GB** | **`llama3.1:8b`** ✅ start here | ~4.7 GB | Comfortable | General chat, writing, reasoning |
| 16 GB | `qwen2.5-coder:7b` | ~4.7 GB | Comfortable | Coding (add as 2nd model) |
| 32 GB | `qwen2.5:14b` | ~9 GB | Slower, smarter | Deeper reasoning, better code |
| 32 GB+ + GPU 12 GB+ VRAM | `qwen2.5:32b` / `llama3.1:70b` (Q4) | 19–40 GB | Slow on CPU, fast on GPU | Best local quality |

**Rules of thumb**
- The `Q4` quantised versions Ollama pulls by default lose very little quality and halve the size — always use the default tag first.
- A model roughly needs: *file size + ~2 GB* free RAM while running.
- No GPU? It still works on CPU — an 8B model gives roughly 5–15 words/sec on a modern CPU. A GPU just makes it faster.
- Also pull the embedding model (274 MB) if you want to chat with your own documents in Step 9: `nomic-embed-text`.

---

## 2. Install Ollama (one-time, online)

1. Go to **https://ollama.com/download** → download **Ollama for Windows** → run the installer (defaults are fine).
2. Ollama now runs in the background (icon in the system tray) and starts automatically on login.
3. Open **PowerShell** and verify:

```powershell
ollama --version
```

4. (Optional, recommended) Move models to a bigger drive — set this **before** pulling models:
   *Settings → search "environment variables" → New user variable:*
   - Name: `OLLAMA_MODELS`
   - Value: `D:\LocalAI\models` (create that folder first)
   Then restart Ollama from the tray icon (right-click → Quit, then launch it again).

---

## 3. Download your models (one-time, online — the last big download)

```powershell
ollama pull llama3.1:8b          # main brain  (~4.7 GB)
ollama pull qwen2.5-coder:7b     # coding specialist (~4.7 GB) — optional
ollama pull nomic-embed-text     # for document chat in Step 9 (~274 MB)
```

Check what you have:

```powershell
ollama list
```

> 💾 **Backup tip:** copy `%USERPROFILE%\.ollama\models` (or your `OLLAMA_MODELS` folder) to an external drive once. If you ever reinstall Windows, copying it back means **zero re-download**.

---

## 4. First run — in the terminal

```powershell
ollama run llama3.1:8b
```

Ask it something, e.g. `Explain AWS VPC in 5 lines`. Exit with `/bye`.

Useful inside the chat: `/set verbose` (shows speed), `/clear`, `/show info`.

---

## 5. Prove it's really offline ✅

1. Turn on **Airplane mode** / unplug the LAN cable.
2. Run `ollama run llama3.1:8b` again and chat.
3. It works identically — because nothing was ever sent anywhere.

**To keep it offline permanently (optional):** Windows Defender Firewall → Outbound rules → New rule → Program → `C:\Users\<you>\AppData\Local\Programs\Ollama\ollama.exe` → Block. Your local chat is unaffected (localhost is not "outbound internet").

From here on, **you never need internet for this project again.**

---

## 6. Create your project

Create this folder structure (the starter zip I gave you already has it — just unzip it to `C:\LocalAI\`):

```
C:\LocalAI\
├── README.md              ← this guide (short version inside the zip)
├── chat.py                ← your private chat app (no pip installs needed)
├── ask.py                 ← one-shot question from the command line
├── doc_chat.py            ← chat with your own .txt/.md documents (Step 9)
├── START-CHAT.bat         ← double-click launcher
├── START-ASK.bat
├── Modelfile              ← your custom assistant (Step 8)
├── prompts\
│   └── system.txt         ← the assistant's personality / instructions
├── docs_to_chat\          ← drop .txt / .md files here for Step 9
└── outputs\               ← save answers / notes here
```

**Why plain Python scripts?** They use only Python's built-in library (`urllib`) to call Ollama at `http://localhost:11434` — so there is **nothing to `pip install`**, and nothing that can break offline.

You only need **Python 3.10+** from https://www.python.org (tick *"Add Python to PATH"* during install). Check: `python --version`.

---

## 7. Use your chat app

Double-click **`START-CHAT.bat`**, or:

```powershell
cd C:\LocalAI
python chat.py
```

```
You: Write a polite leave-request email for 3 days in December
You: /model qwen2.5-coder:7b        ← switch model mid-chat
You: /save                           ← saves the conversation to outputs\
You: /bye
```

One-shot mode (great for quick scripts and batch files):

```powershell
python ask.py "Summarise this in 3 bullets: <paste text>"
python ask.py --model qwen2.5-coder:7b "Write a Python function to rename files by date"
```

The full code for `chat.py` and `ask.py` is **in the appendix below** and also ready-made in the starter zip — if you use the zip, skip to Step 8.

---

## 8. Make it *your* assistant (custom model)

Edit `prompts\system.txt` — e.g.:

```
You are Teddy Local, a concise, practical assistant running fully offline on Saha's PC.
Answer directly, prefer short paragraphs and bullet points.
For coding questions, give complete runnable code with a one-line explanation.
If you don't know something, say so — never invent facts, prices or dates.
```

Then build your personal model from it (one command, takes seconds — it reuses the base model, no extra download):

```powershell
cd C:\LocalAI
ollama create teddy-local -f Modelfile
python chat.py --model teddy-local
```

Your `Modelfile` (already in the zip):

```
FROM llama3.1:8b
PARAMETER temperature 0.7
PARAMETER num_ctx 8192
SYSTEM """<contents of prompts\system.txt — the create script in the zip does this for you;
          if creating by hand, paste the text here instead>"""
```

> Note: if you create the Modelfile by hand, paste the system text directly between the `"""` marks. The zip's `build-my-model.bat` does the paste automatically.

---

## 9. Chat with your own documents (offline RAG — no cloud, no vector DB install)

1. Copy plain-text notes (`.txt` / `.md`) into `docs_to_chat\`.
   PDFs? First convert: open in Word/Edge → Save/Print as text, or use any offline converter you already have. (Plain text keeps this dependency-free.)
2. Run:

```powershell
python doc_chat.py
```

How it works, simply: the script splits your files into chunks, asks `nomic-embed-text` (via Ollama) for an embedding of each chunk, stores them in a local `index.json`, and for each question retrieves the 4 closest chunks and pastes them into the prompt. Everything — index included — stays in `C:\LocalAI\`.

First run builds the index (a minute or two on CPU). Later runs reuse it; run `python doc_chat.py --rebuild` after adding new files.

---

## 10. Optional: a browser UI (ChatGPT-style page)

Pick **one** — both are optional, your Python chat already covers daily use.

**Option A — Open WebUI (nicest, needs Docker Desktop)**
1. Install Docker Desktop (one-time, online).
2. PowerShell:
```powershell
docker run -d -p 3000:8080 --add-host=host.docker.internal:host-gateway -v open-webui:/app/backend/data --name open-webui --restart always ghcr.io/open-webui/open-webui:main
```
3. Open **http://localhost:3000**, create the local admin account (stored only on your PC), pick `llama3.1:8b`. Works offline after the first image pull.

**Option B — LM Studio (no Docker, no terminal)**
Download from https://lmstudio.ai, load the same class of models from its library, click **Start Server** — it exposes an OpenAI-compatible local API on port `1234`. Good if you prefer clicking over commands. (LM Studio and Ollama can coexist; just don't run both models at once on a 16 GB machine.)

---

## 11. Optional: offline coding assistant in VS Code

1. Install the **Continue** extension in VS Code (one-time, online).
2. In Continue's config (`~\.continue\config.yaml`), point it at Ollama:

```yaml
models:
  - name: Local Llama
    provider: ollama
    model: llama3.1:8b
  - name: Local Coder
    provider: ollama
    model: qwen2.5-coder:7b
    roles: [autocomplete, edit, apply]
```

3. Disconnect the internet — code completion and chat keep working, and your code never leaves the machine. This is the safest way to use AI on work code you're not allowed to upload.

---

## 12. Performance tuning (only if it feels slow)

| Knob | How | Effect |
|---|---|---|
| Use the GPU | Nothing to do if you have NVIDIA + current drivers — Ollama uses it automatically. Check with `ollama ps` (shows `100% GPU`) | Biggest speedup |
| Smaller context | In Modelfile: `PARAMETER num_ctx 4096` (default is large) | Less RAM, faster first reply |
| Keep model loaded | `$env:OLLAMA_KEEP_ALIVE="30m"` before starting Ollama | No reload wait between chats |
| One model at a time | `ollama stop llama3.1:8b` before loading another on 16 GB | Prevents swapping/slowness |
| Close heavy apps | Browser with 40 tabs eats the RAM the model needs | Frees several GB |

Check what's loaded right now: `ollama ps` · Logs (Windows): `%LOCALAPPDATA%\Ollama\server.log`

---

## 13. Daily-use cheat sheet

```powershell
ollama list                    # models on disk
ollama run llama3.1:8b         # quick terminal chat
ollama pull <model>            # download a new model (needs internet, once per model)
ollama rm <model>              # delete a model, free disk space
ollama ps                      # what's loaded in RAM/GPU right now
ollama stop <model>            # unload it
```

Models worth trying later (pull one at a time, delete what you don't like):
`mistral:7b` (fast, good English) · `qwen2.5:7b` (strong multilingual — incl. Hindi/Bengali basics) · `deepseek-r1:8b` (shows its reasoning, good for study/exam prep) · `llava:7b` (can describe images).

---

## 14. Troubleshooting

| Problem | Fix |
|---|---|
| `ollama is not recognized` | Close and reopen PowerShell after install; if still broken, reinstall Ollama |
| `connection refused` at localhost:11434 | Ollama isn't running — launch it from the Start menu / tray |
| Replies are very slow | Model too big for your RAM → drop to the 3B/7B row in Step 1; check `ollama ps` says GPU if you have one |
| `out of memory` / PC freezes | `ollama stop --all`-equivalent: `ollama ps`, then `ollama stop <model>`; use a smaller model |
| Model answers in the wrong language / rambles | Lower temperature in Modelfile (`0.3`), tighten `prompts\system.txt` |
| Port 11434 already in use | Another Ollama instance is running — quit it from the tray, start one |
| Want a completely fresh start | `ollama rm` each model, delete `C:\LocalAI`, done — nothing else was installed system-wide except Ollama itself |

---

## 15. Privacy & safety notes

- With the firewall rule in Step 5, this setup **cannot** send anything out — verify anytime in Task Manager → Performance → your network stays at 0 while chatting offline.
- Your chat history exists **only** where you save it (`outputs\`). `/save` is manual on purpose.
- Don't paste company-confidential material into *any* AI out of habit — but note the whole point of this setup: for sensitive text, this local model is the **safe** option compared to any cloud chatbot.
- Keep the model-folder backup (Step 3) — it's your offline reinstall kit.

---

## 16. Where to take it next (when you're ready)

1. **Voice:** connect this local brain to your desktop Teddy assistant — replace its cloud/web answers with `ask.py` calls, so Teddy thinks offline too.
2. **Study mode:** `deepseek-r1:8b` + your exam notes in `docs_to_chat\` = an offline tutor for cert prep.
3. **Automation:** schedule `ask.py` in Task Scheduler for morning summaries of a notes file — still fully offline.
4. **Bigger brain:** if you add RAM/a GPU later, only Step 1's table changes — same project, same scripts.

---

## Appendix A — `chat.py` (full code)

```python
"""Private offline chat with a local Ollama model. Stdlib only — no pip installs."""
import argparse, json, sys, urllib.request
from datetime import datetime
from pathlib import Path

API = "http://localhost:11434/api/chat"
HERE = Path(__file__).parent

def stream_chat(model, messages):
    payload = json.dumps({"model": model, "messages": messages, "stream": True}).encode()
    req = urllib.request.Request(API, data=payload, headers={"Content-Type": "application/json"})
    reply = ""
    with urllib.request.urlopen(req) as resp:
        for line in resp:
            chunk = json.loads(line)
            text = chunk.get("message", {}).get("content", "")
            print(text, end="", flush=True)
            reply += text
            if chunk.get("done"):
                break
    print()
    return reply

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="llama3.1:8b")
    args = ap.parse_args()
    model = args.model
    system_file = HERE / "prompts" / "system.txt"
    messages = []
    if system_file.exists():
        messages.append({"role": "system", "content": system_file.read_text(encoding="utf-8")})
    print(f"Local AI chat — model: {model} — fully offline. Commands: /model <name>, /save, /bye")
    while True:
        try:
            user = input("\nYou: ").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if not user:
            continue
        if user == "/bye":
            break
        if user == "/save":
            out = HERE / "outputs" / f"chat-{datetime.now():%Y%m%d-%H%M%S}.json"
            out.parent.mkdir(exist_ok=True)
            out.write_text(json.dumps(messages, indent=2, ensure_ascii=False), encoding="utf-8")
            print(f"Saved to {out}")
            continue
        if user.startswith("/model "):
            model = user.split(maxsplit=1)[1]
            print(f"Switched to {model}")
            continue
        messages.append({"role": "user", "content": user})
        try:
            reply = stream_chat(model, messages)
        except Exception as e:
            print(f"[Could not reach Ollama at {API} — is it running? {e}]")
            messages.pop()
            continue
        messages.append({"role": "assistant", "content": reply})

if __name__ == "__main__":
    main()
```

## Appendix B — `ask.py` (full code)

```python
"""One-shot offline question:  python ask.py "your question"  [--model name]"""
import argparse, json, sys, urllib.request

ap = argparse.ArgumentParser()
ap.add_argument("question")
ap.add_argument("--model", default="llama3.1:8b")
a = ap.parse_args()
payload = json.dumps({"model": a.model,
                      "messages": [{"role": "user", "content": a.question}],
                      "stream": False}).encode()
req = urllib.request.Request("http://localhost:11434/api/chat", data=payload,
                             headers={"Content-Type": "application/json"})
with urllib.request.urlopen(req) as r:
    print(json.loads(r.read())["message"]["content"])
```

## Appendix C — `doc_chat.py` (full code, simple RAG)

```python
"""Chat with your own .txt/.md files in docs_to_chat\ — offline, via Ollama embeddings.
First run builds index.json; run with --rebuild after adding files."""
import json, math, sys, urllib.request
from pathlib import Path

HERE = Path(__file__).parent
DOCS = HERE / "docs_to_chat"
INDEX = HERE / "index.json"
CHAT_MODEL, EMBED_MODEL = "llama3.1:8b", "nomic-embed-text"

def call(url, payload):
    req = urllib.request.Request(url, data=json.dumps(payload).encode(),
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req) as r:
        return json.loads(r.read())

def embed(text):
    return call("http://localhost:11434/api/embeddings",
                {"model": EMBED_MODEL, "prompt": text})["embedding"]

def chunks(text, size=900):
    return [text[i:i+size] for i in range(0, len(text), size)]

def build_index():
    items = []
    for f in sorted(DOCS.glob("*.*")):
        if f.suffix.lower() in (".txt", ".md"):
            for c in chunks(f.read_text(encoding="utf-8", errors="ignore")):
                items.append({"file": f.name, "text": c, "vec": embed(c)})
            print(f"indexed {f.name}")
    INDEX.write_text(json.dumps(items), encoding="utf-8")
    return items

def cosine(a, b):
    dot = sum(x*y for x, y in zip(a, b))
    return dot / (math.sqrt(sum(x*x for x in a)) * math.sqrt(sum(y*y for y in b)) + 1e-9)

items = build_index() if ("--rebuild" in sys.argv or not INDEX.exists()) \
        else json.loads(INDEX.read_text(encoding="utf-8"))
print(f"{len(items)} chunks ready. Ask about your documents — /bye to exit.")
while True:
    q = input("\nYou: ").strip()
    if q == "/bye" or not q:
        if q == "/bye": break
        continue
    qv = embed(q)
    top = sorted(items, key=lambda it: cosine(qv, it["vec"]), reverse=True)[:4]
    context = "\n\n".join(f"[{it['file']}] {it['text']}" for it in top)
    ans = call("http://localhost:11434/api/chat",
               {"model": CHAT_MODEL, "stream": False,
                "messages": [
                    {"role": "system", "content": "Answer using ONLY the context below. "
                     "If the context doesn't contain the answer, say you don't find it in the documents."},
                    {"role": "user", "content": f"Context:\n{context}\n\nQuestion: {q}"}]})
    print("\nAI:", ans["message"]["content"])
```

---

*Guide version 1.0 — prepared for Saha's Windows PC. Models named are the current well-tested open-weight options for this class of hardware; if a pull name ever fails, check `ollama.com/library` for the current tag — that is the only step that needs internet anyway.*
