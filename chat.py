"""Private offline chat with a local Ollama model. Standard library only."""

from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile
from collections.abc import Iterator, Sequence
from datetime import datetime
from pathlib import Path
from typing import Any, cast

from ollama_client import OllamaClient, OllamaError
from runtime_config import ConfigurationError, load_runtime_config

HERE = Path(__file__).resolve().parent
DEFAULT_MODEL = "llama3.2:3b"


def stream_chat(
    client: OllamaClient, model: str, messages: Sequence[dict[str, str]]
) -> str:
    """Print and return one complete streamed assistant response."""

    chunks = cast(
        Iterator[dict[str, Any]], client.chat(model, messages, stream=True)
    )
    reply = ""
    for chunk in chunks:
        text = chunk["message"]["content"]
        print(text, end="", flush=True)
        reply += text
    print()
    return reply


def save_conversation(
    output_dir: Path,
    messages: Sequence[dict[str, str]],
    *,
    timestamp: datetime | None = None,
) -> Path:
    """Atomically save a conversation in the configured output directory."""

    output_dir.mkdir(parents=True, exist_ok=True)
    moment = datetime.now() if timestamp is None else timestamp
    output = output_dir / f"chat-{moment:%Y%m%d-%H%M%S}.json"
    temporary: Path | None = None

    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=output_dir,
            prefix=f".{output.name}.",
            suffix=".tmp",
            delete=False,
        ) as handle:
            temporary = Path(handle.name)
            json.dump(messages, handle, indent=2, ensure_ascii=False)
            handle.flush()
            os.fsync(handle.fileno())
        temporary.replace(output)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)

    return output


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", default=DEFAULT_MODEL)
    args = parser.parse_args()
    model = args.model

    try:
        config = load_runtime_config()
    except ConfigurationError as error:
        raise SystemExit(f"Configuration error: {error}") from error

    client = OllamaClient(
        config.ollama_base_url,
        config.request_timeout_seconds,
    )
    if not client.preflight():
        raise SystemExit(1)

    system_file = HERE / "prompts" / "system.txt"
    messages: list[dict[str, str]] = []
    if system_file.exists():
        messages.append(
            {"role": "system", "content": system_file.read_text(encoding="utf-8")}
        )

    print(
        f"Local AI chat - model: {model} - fully offline. "
        "Commands: /model <name>, /save, /clear, /bye"
    )
    while True:
        try:
            user = input("\nYou: ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break

        if not user:
            continue
        if user == "/bye":
            break
        if user == "/save":
            try:
                output = save_conversation(config.outputs_dir, messages)
            except OSError as error:
                print(
                    f"Could not save conversation to {config.outputs_dir}: {error}",
                    file=sys.stderr,
                )
            else:
                print(f"Saved to {output}")
            continue
        if user == "/clear":
            messages = (
                messages[:1]
                if messages and messages[0]["role"] == "system"
                else []
            )
            print("Conversation cleared.")
            continue
        if user.startswith("/model "):
            model = user.split(maxsplit=1)[1]
            print(f"Switched to {model}")
            continue

        messages.append({"role": "user", "content": user})
        try:
            reply = stream_chat(client, model, messages)
        except OllamaError as error:
            messages.pop()
            print(f"\nCould not use Ollama: {error}", file=sys.stderr)
            continue
        messages.append({"role": "assistant", "content": reply})


if __name__ == "__main__":
    main()
