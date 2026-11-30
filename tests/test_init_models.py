"""Focused unit tests for the explicit model initialization entry point."""

from __future__ import annotations

import io
import unittest
from pathlib import Path
from unittest.mock import patch

import init_models
from runtime_config import RuntimeConfig


class RecordingClient:
    def __init__(self, tags: set[str], *, ready: bool = True) -> None:
        self.available_tags = tags
        self.ready = ready
        self.events: list[tuple[object, ...]] = []

    def endpoint(self, operation: str) -> str:
        return f"http://ollama:11434/api/{operation}"

    def preflight(self, *, wait_seconds: float, stderr: io.StringIO) -> bool:
        self.events.append(("preflight", wait_seconds))
        if not self.ready:
            print("Ollama connection failure during version", file=stderr)
        return self.ready

    def pull(self, model: str) -> None:
        self.events.append(("pull", model))

    def create(self, model: str, modelfile: str) -> None:
        self.events.append(("create", model, modelfile))

    def tags(self) -> set[str]:
        self.events.append(("tags",))
        return self.available_tags


def make_config(modelfile: Path) -> RuntimeConfig:
    root = modelfile.parent
    return RuntimeConfig(
        ollama_base_url="http://ollama:11434",
        docs_dir=root / "docs",
        outputs_dir=root / "outputs",
        index_path=root / "index.json",
        modelfile=modelfile,
        api_wait_seconds=12,
        request_timeout_seconds=30,
    )


class InitializationTests(unittest.TestCase):
    def test_initialization_uses_fixed_order_content_and_normalized_tags(self) -> None:
        modelfile = Path("C:/configured/Modelfile")
        content = "FROM llama3.2:3b\nSYSTEM test\n"
        client = RecordingClient(
            {
                "LLAMA3.2:3B",
                "nomic-embed-text:latest",
                "teddy-local:latest",
                "extra-model:latest",
            }
        )
        stdout = io.StringIO()

        with patch("init_models._read_modelfile", return_value=content) as read:
            init_models.initialize_models(
                make_config(modelfile),
                client=client,  # type: ignore[arg-type]
                stdout=stdout,
                stderr=io.StringIO(),
            )

        read.assert_called_once_with(modelfile)
        self.assertEqual(
            client.events,
            [
                ("preflight", 12),
                ("pull", "llama3.2:3b"),
                ("pull", "nomic-embed-text"),
                ("create", "teddy-local", content),
                ("tags",),
            ],
        )
        output = stdout.getvalue()
        self.assertIn("Waiting for Ollama API", output)
        self.assertIn("Initialization complete", output)
        self.assertNotIn(content, output)

    def test_rerun_repeats_idempotent_operations_without_delete_calls(self) -> None:
        modelfile = Path("C:/configured/Modelfile")
        client = RecordingClient(
            {"llama3.2:3b", "nomic-embed-text", "teddy-local"}
        )
        config = make_config(modelfile)

        with patch(
            "init_models._read_modelfile", return_value="FROM llama3.2:3b\n"
        ):
            for _ in range(2):
                init_models.initialize_models(
                    config,
                    client=client,  # type: ignore[arg-type]
                    stdout=io.StringIO(),
                    stderr=io.StringIO(),
                )

        self.assertEqual(
            [event[0] for event in client.events],
            ["preflight", "pull", "pull", "create", "tags"] * 2,
        )

    def test_readiness_timeout_skips_all_model_operations(self) -> None:
        client = RecordingClient(set(), ready=False)
        stderr = io.StringIO()

        with self.assertRaises(init_models.InitializationError) as raised:
            init_models.initialize_models(
                make_config(Path("C:/missing/Modelfile")),
                client=client,  # type: ignore[arg-type]
                stdout=io.StringIO(),
                stderr=stderr,
            )

        self.assertEqual(client.events, [("preflight", 12)])
        self.assertEqual(raised.exception.operation, "wait for API readiness")
        self.assertIn("llama3.2:3b", raised.exception.model)
        self.assertIn("connection failure", stderr.getvalue().lower())

    def test_missing_normalized_tag_reports_readiness_and_model_context(self) -> None:
        with self.assertRaises(init_models.InitializationError) as raised:
            init_models.verify_required_models(
                {"llama3.2:3b", "nomic-embed-text:latest"}
            )

        self.assertEqual(raised.exception.operation, "readiness check")
        self.assertEqual(raised.exception.model, "teddy-local")
        self.assertIn("missing", raised.exception.detail)

    def test_main_returns_nonzero_and_prints_operation_and_model(self) -> None:
        error = init_models.InitializationError(
            "pull", "nomic-embed-text", "server unavailable"
        )
        stderr = io.StringIO()

        with patch("init_models.load_runtime_config"), patch(
            "init_models.initialize_models", side_effect=error
        ), patch("init_models.sys.stderr", stderr):
            status = init_models.main()

        self.assertEqual(status, 1)
        message = stderr.getvalue()
        self.assertIn("pull", message)
        self.assertIn("nomic-embed-text", message)


if __name__ == "__main__":
    unittest.main()
