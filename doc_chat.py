"""Chat offline with .txt and .md files stored in a configured directory."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import sys
import tempfile
from pathlib import Path
from typing import Any

from ollama_client import OllamaClient, OllamaError
from runtime_config import ConfigurationError, RuntimeConfig, load_runtime_config

DEFAULT_CHAT_MODEL = "llama3.2:3b"
DEFAULT_EMBED_MODEL = "nomic-embed-text"
SUPPORTED_DOCUMENT_SUFFIXES = {".txt", ".md"}

Index = dict[str, Any]


class RuntimePathError(OSError):
    """Raised when a configured document or index path cannot be used."""


def chunks(text: str, size: int = 900, overlap: int = 100):
    step = size - overlap
    for start in range(0, len(text), step):
        chunk = text[start : start + size].strip()
        if chunk:
            yield chunk


def validate_docs_dir(docs_dir: Path) -> None:
    """Ensure the configured document mount exists and can be listed."""

    if not docs_dir.exists():
        raise RuntimePathError(
            f"Configured document directory does not exist: {docs_dir}"
        )
    if not docs_dir.is_dir():
        raise RuntimePathError(
            f"Configured document directory is not a directory: {docs_dir}"
        )
    try:
        next(docs_dir.iterdir(), None)
    except OSError as error:
        raise RuntimePathError(
            f"Configured document directory is not readable: {docs_dir}: {error}"
        ) from error


def _document_paths(docs_dir: Path) -> list[Path]:
    validate_docs_dir(docs_dir)
    try:
        return [
            path
            for path in sorted(docs_dir.iterdir(), key=lambda item: item.name)
            if path.is_file() and path.suffix.lower() in SUPPORTED_DOCUMENT_SUFFIXES
        ]
    except OSError as error:
        raise RuntimePathError(
            f"Could not read configured document directory {docs_dir}: {error}"
        ) from error


def document_fingerprint(docs_dir: Path) -> str:
    """Hash sorted supported document names and contents."""

    digest = hashlib.sha256()
    for path in _document_paths(docs_dir):
        try:
            content = path.read_bytes()
        except OSError as error:
            raise RuntimePathError(
                f"Could not read document {path} from configured directory "
                f"{docs_dir}: {error}"
            ) from error
        digest.update(path.name.encode("utf-8"))
        digest.update(content)
    return digest.hexdigest()


def _valid_index(index: object) -> bool:
    if not isinstance(index, dict):
        return False
    if not isinstance(index.get("embed_model"), str):
        return False
    if not isinstance(index.get("fingerprint"), str):
        return False
    items = index.get("items")
    if not isinstance(items, list):
        return False

    for item in items:
        if not isinstance(item, dict):
            return False
        if not isinstance(item.get("file"), str):
            return False
        if not isinstance(item.get("text"), str):
            return False
        vector = item.get("vec")
        if not isinstance(vector, list) or not all(
            isinstance(value, (int, float))
            and not isinstance(value, bool)
            and math.isfinite(value)
            for value in vector
        ):
            return False
    return True


def _read_index(index_path: Path) -> tuple[Index | None, str | None]:
    if not index_path.exists():
        return None, "missing"
    if not index_path.is_file():
        raise RuntimePathError(
            f"Configured index path is not a file: {index_path}"
        )

    try:
        value = json.loads(index_path.read_text(encoding="utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return None, "malformed"
    except OSError as error:
        raise RuntimePathError(
            f"Could not read configured index path {index_path}: {error}"
        ) from error

    if not _valid_index(value):
        return None, "malformed"
    return value, None


def _atomic_write_index(index_path: Path, index: Index) -> None:
    """Write an index through a sibling temporary file, then replace it."""

    parent = index_path.parent
    if not parent.exists():
        raise RuntimePathError(
            f"Configured index directory does not exist: {parent}"
        )
    if not parent.is_dir():
        raise RuntimePathError(
            f"Configured index directory is not a directory: {parent}"
        )

    temporary_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=parent,
            prefix=f".{index_path.name}.",
            suffix=".tmp",
            delete=False,
        ) as temporary:
            temporary_path = Path(temporary.name)
            json.dump(index, temporary, ensure_ascii=False)
            temporary.flush()
            os.fsync(temporary.fileno())
        temporary_path.replace(index_path)
    except (OSError, TypeError, ValueError) as error:
        raise RuntimePathError(
            f"Could not persist configured index path {index_path}: {error}"
        ) from error
    finally:
        if temporary_path is not None:
            try:
                temporary_path.unlink(missing_ok=True)
            except OSError:
                pass


def build_index(
    docs_dir: Path,
    index_path: Path,
    embed_model: str,
    client: OllamaClient,
) -> Index:
    """Build and atomically persist an index for the configured documents."""

    items: list[dict[str, Any]] = []
    for path in _document_paths(docs_dir):
        try:
            text = path.read_text(encoding="utf-8", errors="ignore")
        except OSError as error:
            raise RuntimePathError(
                f"Could not read document {path} from configured directory "
                f"{docs_dir}: {error}"
            ) from error
        for chunk in chunks(text):
            items.append(
                {
                    "file": path.name,
                    "text": chunk,
                    "vec": client.embedding(embed_model, chunk),
                }
            )
        print(f"Indexed {path.name}")

    index: Index = {
        "embed_model": embed_model,
        "fingerprint": document_fingerprint(docs_dir),
        "items": items,
    }
    _atomic_write_index(index_path, index)
    return index


def load_or_build_index(
    config: RuntimeConfig,
    client: OllamaClient,
    embed_model: str,
    *,
    rebuild: bool = False,
) -> Index:
    """Reuse a current index or rebuild for every invalidation condition."""

    fingerprint = document_fingerprint(config.docs_dir)
    index: Index | None = None
    reason = "explicitly requested" if rebuild else None

    if not rebuild:
        index, reason = _read_index(config.index_path)
        if index is not None and index["fingerprint"] != fingerprint:
            index = None
            reason = "documents changed"
        elif index is not None and index["embed_model"] != embed_model:
            index = None
            reason = "embedding model changed"

    if index is not None:
        return index

    if reason == "documents changed":
        print("Documents changed; rebuilding the local index.")
    elif reason == "embedding model changed":
        print("Embedding model changed; rebuilding the local index.")
    elif reason == "malformed":
        print("Local index is malformed; rebuilding it.")

    return build_index(config.docs_dir, config.index_path, embed_model, client)


def cosine(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    magnitude = math.sqrt(sum(x * x for x in a)) * math.sqrt(sum(y * y for y in b))
    return dot / (magnitude + 1e-9)


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--rebuild", action="store_true")
    parser.add_argument("--model", default=DEFAULT_CHAT_MODEL)
    parser.add_argument("--embed-model", default=DEFAULT_EMBED_MODEL)
    return parser.parse_args()


def main() -> None:
    args = _parse_args()
    try:
        config = load_runtime_config()
        validate_docs_dir(config.docs_dir)
    except (ConfigurationError, RuntimePathError) as error:
        raise SystemExit(str(error)) from error

    client = OllamaClient(
        config.ollama_base_url,
        config.request_timeout_seconds,
    )
    if not client.preflight():
        raise SystemExit(1)

    try:
        index = load_or_build_index(
            config,
            client,
            args.embed_model,
            rebuild=args.rebuild,
        )
    except OllamaError as error:
        raise SystemExit(f"Could not build the index through Ollama: {error}") from error
    except RuntimePathError as error:
        raise SystemExit(str(error)) from error

    items = index["items"]
    if not items:
        raise SystemExit("No .txt or .md documents found in docs_to_chat.")

    print(f"{len(items)} chunks ready. Ask about your documents; use /bye to exit.")
    while True:
        try:
            question = input("\nYou: ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if question == "/bye":
            break
        if not question:
            continue

        try:
            question_vector = client.embedding(args.embed_model, question)
            top = sorted(
                items,
                key=lambda item: cosine(question_vector, item["vec"]),
                reverse=True,
            )[:4]
            context = "\n\n".join(
                f"[{item['file']}] {item['text']}" for item in top
            )
            answer = client.chat(
                args.model,
                [
                    {
                        "role": "system",
                        "content": (
                            "Answer using only the supplied document context. "
                            "If the context does not contain the answer, say that "
                            "you did not find it in the documents. Cite source filenames."
                        ),
                    },
                    {
                        "role": "user",
                        "content": f"Context:\n{context}\n\nQuestion: {question}",
                    },
                ],
                stream=False,
            )
        except OllamaError as error:
            print(f"[Could not use Ollama: {error}]", file=sys.stderr)
            continue

        assert isinstance(answer, dict)
        print("\nAI:", answer["message"]["content"])


if __name__ == "__main__":
    main()
