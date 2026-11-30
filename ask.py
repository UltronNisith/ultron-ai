"""Ask one offline question through a local Ollama model."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Sequence

from ollama_client import OllamaClient, OllamaError
from runtime_config import ConfigurationError, load_runtime_config

HERE = Path(__file__).resolve().parent
DEFAULT_MODEL = "llama3.2:3b"


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("question")
    parser.add_argument("--model", default=DEFAULT_MODEL)
    args = parser.parse_args(argv)

    try:
        config = load_runtime_config()
    except ConfigurationError as error:
        print(f"Invalid runtime configuration: {error}", file=sys.stderr)
        return 2

    client = OllamaClient(
        config.ollama_base_url,
        timeout_seconds=config.request_timeout_seconds,
    )
    if not client.preflight():
        return 1

    messages = []
    system_file = HERE / "prompts" / "system.txt"
    if system_file.exists():
        messages.append(
            {"role": "system", "content": system_file.read_text(encoding="utf-8")}
        )
    messages.append({"role": "user", "content": args.question})

    try:
        result = client.chat(args.model, messages, stream=False)
    except OllamaError as error:
        print(f"Could not use Ollama: {error}", file=sys.stderr)
        return 1

    print(result["message"]["content"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
