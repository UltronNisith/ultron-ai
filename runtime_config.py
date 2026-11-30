"""Environment-based runtime configuration for Teddy Local AI.

The configuration is loaded on demand so callers and tests can supply a runtime
environment without depending on values captured when this module was imported.
"""

from __future__ import annotations

import math
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Mapping
from urllib.parse import urlsplit

PROJECT_ROOT = Path(__file__).resolve().parent

DEFAULT_OLLAMA_BASE_URL = "http://localhost:11434"
DEFAULT_API_WAIT_SECONDS = 120.0
DEFAULT_REQUEST_TIMEOUT_SECONDS = 300.0
MAX_API_WAIT_SECONDS = 3600.0
MAX_REQUEST_TIMEOUT_SECONDS = 3600.0


class ConfigurationError(ValueError):
    """Raised when a runtime environment override is invalid."""


@dataclass(frozen=True, slots=True)
class RuntimeConfig:
    """Resolved settings shared by host and container entry points."""

    ollama_base_url: str
    docs_dir: Path
    outputs_dir: Path
    index_path: Path
    modelfile: Path
    api_wait_seconds: float
    request_timeout_seconds: float

    @classmethod
    def from_env(
        cls, environ: Mapping[str, str] | None = None
    ) -> "RuntimeConfig":
        """Resolve configuration from *environ* or the current process environment."""

        values = os.environ if environ is None else environ
        return cls(
            ollama_base_url=_base_url(values),
            docs_dir=_path(values, "LOAI_DOCS_DIR", PROJECT_ROOT / "docs_to_chat"),
            outputs_dir=_path(values, "LOAI_OUTPUTS_DIR", PROJECT_ROOT / "outputs"),
            index_path=_path(values, "LOAI_INDEX_PATH", PROJECT_ROOT / "index.json"),
            modelfile=_path(values, "LOAI_MODELFILE", PROJECT_ROOT / "Modelfile"),
            api_wait_seconds=_bounded_seconds(
                values,
                "LOAI_API_WAIT_SECONDS",
                DEFAULT_API_WAIT_SECONDS,
                MAX_API_WAIT_SECONDS,
            ),
            request_timeout_seconds=_bounded_seconds(
                values,
                "LOAI_REQUEST_TIMEOUT_SECONDS",
                DEFAULT_REQUEST_TIMEOUT_SECONDS,
                MAX_REQUEST_TIMEOUT_SECONDS,
            ),
        )


def load_runtime_config(
    environ: Mapping[str, str] | None = None,
) -> RuntimeConfig:
    """Return runtime configuration resolved when this function is called."""

    return RuntimeConfig.from_env(environ)


def _override(environ: Mapping[str, str], name: str) -> str | None:
    if name not in environ:
        return None
    value = environ[name]
    if not isinstance(value, str) or not value.strip():
        raise ConfigurationError(f"{name} must not be empty")
    return value


def _base_url(environ: Mapping[str, str]) -> str:
    override = _override(environ, "OLLAMA_BASE_URL")
    value = DEFAULT_OLLAMA_BASE_URL if override is None else override
    normalized = value.rstrip("/")

    try:
        parsed = urlsplit(normalized)
        parsed.port
    except ValueError as error:
        raise ConfigurationError("OLLAMA_BASE_URL must be a valid HTTP(S) base URL") from error

    if (
        parsed.scheme not in {"http", "https"}
        or not parsed.hostname
        or parsed.query
        or parsed.fragment
    ):
        raise ConfigurationError("OLLAMA_BASE_URL must be a valid HTTP(S) base URL")
    return normalized


def _path(environ: Mapping[str, str], name: str, default: Path) -> Path:
    override = _override(environ, name)
    if override is None:
        return default

    path = Path(override)
    if not path.is_absolute():
        raise ConfigurationError(f"{name} must be an absolute path")
    return path


def _bounded_seconds(
    environ: Mapping[str, str],
    name: str,
    default: float,
    maximum: float,
) -> float:
    override = _override(environ, name)
    if override is None:
        return default

    try:
        seconds = float(override)
    except ValueError as error:
        raise ConfigurationError(f"{name} must be a number of seconds") from error

    if not math.isfinite(seconds) or seconds <= 0 or seconds > maximum:
        raise ConfigurationError(f"{name} must be greater than 0 and at most {maximum:g}")
    return seconds
