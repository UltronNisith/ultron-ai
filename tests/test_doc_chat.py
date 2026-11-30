"""Focused unit tests for configurable document chat and index persistence."""

from __future__ import annotations

import io
import json
import sys
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

import doc_chat
from ollama_client import OllamaConnectionError
from runtime_config import RuntimeConfig

FIXTURE_ROOT = Path(__file__).resolve().parent / "fixtures" / "doc_chat"


class FakeClient:
    def __init__(self) -> None:
        self.embedding_calls: list[tuple[str, str]] = []
        self.chat_calls: list[tuple[str, list[dict[str, str]], bool]] = []
        self.events: list[str] = []

    def preflight(self) -> bool:
        self.events.append("preflight")
        return True

    def embedding(self, model: str, text: str) -> list[float]:
        self.events.append("embedding")
        self.embedding_calls.append((model, text))
        return [1.0]

    def chat(
        self, model: str, messages: list[dict[str, str]], stream: bool = False
    ) -> dict[str, object]:
        self.events.append("chat")
        self.chat_calls.append((model, messages, stream))
        return {"message": {"content": "grounded answer"}, "done": True}


def make_config(
    *, docs_dir: Path | None = None, index_name: str = "index.json"
) -> RuntimeConfig:
    return RuntimeConfig(
        ollama_base_url="http://configured:11434",
        docs_dir=docs_dir or FIXTURE_ROOT / "docs",
        outputs_dir=FIXTURE_ROOT,
        index_path=FIXTURE_ROOT / "state" / index_name,
        modelfile=FIXTURE_ROOT / "Modelfile",
        api_wait_seconds=120,
        request_timeout_seconds=30,
    )


def valid_index(fingerprint: str, embed_model: str = "embed-new") -> dict[str, object]:
    return {
        "embed_model": embed_model,
        "fingerprint": fingerprint,
        "items": [{"file": "guide.md", "text": "body", "vec": [1.0]}],
    }


class DocumentIndexTests(unittest.TestCase):
    def test_every_index_invalidation_condition_rebuilds_and_current_index_reuses(self) -> None:
        config = make_config(index_name="invalidation-index.json")
        self.addCleanup(config.index_path.unlink, missing_ok=True)
        fingerprint = doc_chat.document_fingerprint(config.docs_dir)
        cases = (
            ("missing", None, False, True),
            ("malformed-json", "{", False, True),
            (
                "malformed-schema",
                json.dumps({"embed_model": "embed-new", "items": []}),
                False,
                True,
            ),
            ("stale", json.dumps(valid_index("old")), False, True),
            (
                "model-mismatch",
                json.dumps(valid_index(fingerprint, "embed-old")),
                False,
                True,
            ),
            ("explicit", json.dumps(valid_index(fingerprint)), True, True),
            ("current", json.dumps(valid_index(fingerprint)), False, False),
        )

        for name, stored, rebuild, should_build in cases:
            with self.subTest(name=name):
                config.index_path.unlink(missing_ok=True)
                if stored is not None:
                    config.index_path.write_text(stored, encoding="utf-8")
                client = FakeClient()
                with redirect_stdout(io.StringIO()):
                    index = doc_chat.load_or_build_index(
                        config,
                        client,  # type: ignore[arg-type]
                        "embed-new",
                        rebuild=rebuild,
                    )

                self.assertEqual(bool(client.embedding_calls), should_build)
                self.assertEqual(index["embed_model"], "embed-new")
                self.assertEqual(index["fingerprint"], fingerprint)
                persisted = json.loads(config.index_path.read_text(encoding="utf-8"))
                self.assertEqual(persisted, index)

    def test_atomic_replace_uses_sibling_temp_and_retains_old_index_on_failure(self) -> None:
        index_path = FIXTURE_ROOT / "state" / "atomic-index.json"
        self.addCleanup(index_path.unlink, missing_ok=True)
        old_content = '{"complete": true}'
        index_path.write_text(old_content, encoding="utf-8")
        replacement_source: list[Path] = []

        def fail_replace(source: Path, target: Path) -> None:
            replacement_source.append(source)
            self.assertEqual(target, index_path)
            raise OSError("replacement denied")

        with patch.object(Path, "replace", autospec=True, side_effect=fail_replace):
            with self.assertRaises(doc_chat.RuntimePathError):
                doc_chat._atomic_write_index(index_path, valid_index("fingerprint"))

        self.assertEqual(index_path.read_text(encoding="utf-8"), old_content)
        self.assertEqual(replacement_source[0].parent, index_path.parent)
        self.assertNotEqual(replacement_source[0], index_path)
        self.assertEqual(list(index_path.parent.glob(".atomic-index.json.*.tmp")), [])

    def test_failed_embedding_retains_prior_complete_index(self) -> None:
        class FailingClient(FakeClient):
            def embedding(self, model: str, text: str) -> list[float]:
                raise OllamaConnectionError(
                    "embed", "http://configured:11434/api/embed", "offline", model=model
                )

        config = make_config(index_name="failed-build-index.json")
        self.addCleanup(config.index_path.unlink, missing_ok=True)
        old_content = json.dumps(valid_index("old"))
        config.index_path.write_text(old_content, encoding="utf-8")

        with self.assertRaises(OllamaConnectionError):
            doc_chat.load_or_build_index(
                config,
                FailingClient(),  # type: ignore[arg-type]
                "embed-new",
            )

        self.assertEqual(config.index_path.read_text(encoding="utf-8"), old_content)

    def test_missing_configured_index_parent_is_not_created(self) -> None:
        config = make_config(index_name="missing-parent/index.json")
        self.assertFalse(config.index_path.parent.exists())

        with self.assertRaisesRegex(
            doc_chat.RuntimePathError, "Configured index directory does not exist"
        ):
            doc_chat.load_or_build_index(
                config,
                FakeClient(),  # type: ignore[arg-type]
                "embed-new",
            )

        self.assertFalse(config.index_path.parent.exists())


class DocumentChatMainTests(unittest.TestCase):
    def test_preflight_precedes_input_and_configured_models_reach_shared_client(self) -> None:
        config = make_config(index_name="main-index.json")
        self.addCleanup(config.index_path.unlink, missing_ok=True)
        fingerprint = doc_chat.document_fingerprint(config.docs_dir)
        config.index_path.write_text(
            json.dumps(valid_index(fingerprint, "custom-embed")), encoding="utf-8"
        )
        client = FakeClient()
        answers = iter(("What is this?", "/bye"))

        def user_input(prompt: str) -> str:
            client.events.append("input")
            return next(answers)

        argv = [
            "doc_chat.py",
            "--model",
            "custom-chat",
            "--embed-model",
            "custom-embed",
        ]
        with patch.object(sys, "argv", argv), patch.object(
            doc_chat, "load_runtime_config", return_value=config
        ), patch.object(doc_chat, "OllamaClient", return_value=client), patch(
            "builtins.input", side_effect=user_input
        ), redirect_stdout(io.StringIO()):
            doc_chat.main()

        self.assertEqual(client.events[0:2], ["preflight", "input"])
        self.assertEqual(client.embedding_calls, [("custom-embed", "What is this?")])
        self.assertEqual(client.chat_calls[0][0], "custom-chat")
        self.assertFalse(client.chat_calls[0][2])

    def test_invalid_document_mount_fails_before_client_preflight(self) -> None:
        missing_docs = FIXTURE_ROOT / "missing-docs"
        config = make_config(docs_dir=missing_docs, index_name="invalid-path-index.json")

        with patch.object(sys, "argv", ["doc_chat.py"]), patch.object(
            doc_chat, "load_runtime_config", return_value=config
        ), patch.object(doc_chat, "OllamaClient") as client_class, self.assertRaises(
            SystemExit
        ) as raised:
            doc_chat.main()

        self.assertIn(str(missing_docs), str(raised.exception))
        client_class.assert_not_called()

    def test_empty_corpus_retains_clear_nonzero_message(self) -> None:
        config = make_config(
            docs_dir=FIXTURE_ROOT / "empty_docs", index_name="empty-index.json"
        )
        self.addCleanup(config.index_path.unlink, missing_ok=True)
        config.index_path.unlink(missing_ok=True)
        client = FakeClient()

        with patch.object(sys, "argv", ["doc_chat.py"]), patch.object(
            doc_chat, "load_runtime_config", return_value=config
        ), patch.object(doc_chat, "OllamaClient", return_value=client), self.assertRaises(
            SystemExit
        ) as raised:
            doc_chat.main()

        self.assertEqual(
            str(raised.exception),
            "No .txt or .md documents found in docs_to_chat.",
        )
        self.assertEqual(client.events, ["preflight"])
        self.assertTrue(config.index_path.exists())


if __name__ == "__main__":
    unittest.main()
