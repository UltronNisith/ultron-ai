"""Explicit, repeatable initialization for Teddy Local AI models."""

from __future__ import annotations

import sys
from collections.abc import Iterable
from pathlib import Path
from typing import TextIO

from ollama_client import OllamaClient, OllamaError
from runtime_config import ConfigurationError, RuntimeConfig, load_runtime_config

BASE_MODEL = "llama3.2:3b"
EMBEDDING_MODEL = "nomic-embed-text"
CUSTOM_MODEL = "teddy-local"
REQUIRED_MODELS = (BASE_MODEL, EMBEDDING_MODEL, CUSTOM_MODEL)
_REQUIRED_MODEL_CONTEXT = ", ".join(REQUIRED_MODELS)


class InitializationError(RuntimeError):
    """A model initialization failure with operation and model context."""

    def __init__(self, operation: str, model: str, detail: str) -> None:
        self.operation = operation
        self.model = model
        self.detail = detail
        super().__init__(f"{operation} failed for model {model}: {detail}")


def normalize_model_name(name: str) -> str:
    """Return an Ollama model name with an explicit, canonical tag."""

    normalized = name.strip().casefold()
    if not normalized:
        return ""

    final_component = normalized.rsplit("/", 1)[-1]
    if ":" not in final_component:
        normalized = f"{normalized}:latest"
    return normalized


def verify_required_models(available_models: Iterable[str]) -> None:
    """Raise when the normalized Ollama tags omit a required model."""

    available = {
        normalized
        for name in available_models
        if (normalized := normalize_model_name(name))
    }
    missing = [
        model
        for model in REQUIRED_MODELS
        if normalize_model_name(model) not in available
    ]
    if missing:
        raise InitializationError(
            "readiness check",
            ", ".join(missing),
            "missing from Ollama tags",
        )


def _read_modelfile(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except (OSError, UnicodeError) as error:
        raise InitializationError(
            "read Modelfile",
            CUSTOM_MODEL,
            f"could not read {path}: {error}",
        ) from error


def initialize_models(
    config: RuntimeConfig,
    *,
    client: OllamaClient | None = None,
    stdout: TextIO | None = None,
    stderr: TextIO | None = None,
) -> None:
    """Prepare and verify every required model in the fixed workflow order."""

    output = sys.stdout if stdout is None else stdout
    error_output = sys.stderr if stderr is None else stderr
    api = client or OllamaClient(
        config.ollama_base_url,
        config.request_timeout_seconds,
    )

    print(
        f"Waiting for Ollama API (up to {config.api_wait_seconds:g}s)...",
        file=output,
    )
    if not api.preflight(
        wait_seconds=config.api_wait_seconds,
        stderr=error_output,
    ):
        raise InitializationError(
            "wait for API readiness",
            _REQUIRED_MODEL_CONTEXT,
            (
                f"{api.endpoint('version')} did not become ready within "
                f"{config.api_wait_seconds:g}s"
            ),
        )

    print(f"Pulling {BASE_MODEL}...", file=output)
    api.pull(BASE_MODEL)

    print(f"Pulling {EMBEDDING_MODEL}...", file=output)
    api.pull(EMBEDDING_MODEL)

    print(f"Reading Modelfile for {CUSTOM_MODEL}...", file=output)
    modelfile = _read_modelfile(config.modelfile)

    print(f"Creating {CUSTOM_MODEL}...", file=output)
    api.create(CUSTOM_MODEL, modelfile)

    print("Verifying required models...", file=output)
    try:
        available_models = api.tags()
    except OllamaError as error:
        raise InitializationError(
            "readiness check",
            _REQUIRED_MODEL_CONTEXT,
            str(error),
        ) from error
    verify_required_models(available_models)

    print(f"Initialization complete: {_REQUIRED_MODEL_CONTEXT}", file=output)


def main() -> int:
    """Run initialization and convert every expected failure to a nonzero exit."""

    try:
        config = load_runtime_config()
        initialize_models(config)
    except ConfigurationError as error:
        print(
            f"Initialization configuration failed for model "
            f"{_REQUIRED_MODEL_CONTEXT}: {error}",
            file=sys.stderr,
        )
        return 2
    except (InitializationError, OllamaError) as error:
        print(f"Initialization failed: {error}", file=sys.stderr)
        return 1
    except Exception as error:
        print(
            f"Initialization operation failed for model "
            f"{_REQUIRED_MODEL_CONTEXT}: {error}",
            file=sys.stderr,
        )
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
