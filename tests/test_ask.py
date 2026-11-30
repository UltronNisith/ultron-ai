"""Regression tests for the one-shot ask workflow."""

from __future__ import annotations

import io
import json
import urllib.error
import unittest
from contextlib import redirect_stderr, redirect_stdout
from unittest.mock import patch

import ask


class FakeResponse:
    def __init__(self, body: object) -> None:
        self._body = json.dumps(body).encode("utf-8")
        self.status = 200

    def __enter__(self) -> "FakeResponse":
        return self

    def __exit__(self, *args: object) -> None:
        return None

    def read(self) -> bytes:
        return self._body


class RecordingOpener:
    def __init__(self, *responses: FakeResponse) -> None:
        self.responses = list(responses)
        self.calls: list[tuple[object, float]] = []

    def __call__(self, request: object, timeout: float) -> FakeResponse:
        self.calls.append((request, timeout))
        return self.responses.pop(0)


class AskWorkflowTests(unittest.TestCase):
    def test_success_uses_preflight_runtime_endpoint_and_default_model(self) -> None:
        opener = RecordingOpener(
            FakeResponse({"version": "0.5.0"}),
            FakeResponse({"message": {"content": "offline answer"}, "done": True}),
        )
        stdout = io.StringIO()
        stderr = io.StringIO()

        with patch.dict(
            "os.environ",
            {
                "OLLAMA_BASE_URL": "http://ollama:11434/",
                "LOAI_REQUEST_TIMEOUT_SECONDS": "17",
            },
            clear=True,
        ), patch("ollama_client.urllib.request.urlopen", opener), redirect_stdout(
            stdout
        ), redirect_stderr(stderr):
            status = ask.main(["What is local AI?"])

        self.assertEqual(status, 0)
        self.assertEqual(stdout.getvalue(), "offline answer\n")
        self.assertEqual(stderr.getvalue(), "")
        self.assertEqual(
            [call[0].full_url for call in opener.calls],
            [
                "http://ollama:11434/api/version",
                "http://ollama:11434/api/chat",
            ],
        )
        self.assertEqual([call[1] for call in opener.calls], [17.0, 17.0])
        payload = json.loads(opener.calls[1][0].data)
        self.assertEqual(payload["model"], ask.DEFAULT_MODEL)
        self.assertIs(payload["stream"], False)
        self.assertEqual(payload["messages"][-1], {"role": "user", "content": "What is local AI?"})
        self.assertEqual(payload["messages"][0]["role"], "system")
        self.assertEqual(
            payload["messages"][0]["content"],
            (ask.HERE / "prompts" / "system.txt").read_text(encoding="utf-8"),
        )

    def test_optional_model_and_complete_question_are_preserved(self) -> None:
        opener = RecordingOpener(
            FakeResponse({"version": "0.5.0"}),
            FakeResponse({"message": {"content": "custom answer"}}),
        )
        question = "Explain AWS VPC in five lines"

        with patch.dict("os.environ", {}, clear=True), patch(
            "ollama_client.urllib.request.urlopen", opener
        ), redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            status = ask.main(["--model", "teddy-local", question])

        self.assertEqual(status, 0)
        payload = json.loads(opener.calls[1][0].data)
        self.assertEqual(payload["model"], "teddy-local")
        self.assertEqual(payload["messages"][-1]["content"], question)

    def test_failed_preflight_is_actionable_nonzero_and_skips_chat(self) -> None:
        stderr = io.StringIO()
        with patch.dict(
            "os.environ", {"OLLAMA_BASE_URL": "http://offline:11434"}, clear=True
        ), patch(
            "ollama_client.urllib.request.urlopen",
            side_effect=urllib.error.URLError("refused"),
        ) as urlopen, redirect_stdout(io.StringIO()), redirect_stderr(stderr):
            status = ask.main(["Will this be sent?"])

        self.assertEqual(status, 1)
        self.assertEqual(urlopen.call_count, 1)
        self.assertIn("Ollama connection failure", stderr.getvalue())
        self.assertIn("http://offline:11434/api/version", stderr.getvalue())

    def test_chat_failure_is_actionable_nonzero(self) -> None:
        stderr = io.StringIO()
        with patch.dict("os.environ", {}, clear=True), patch(
            "ollama_client.urllib.request.urlopen",
            side_effect=[
                FakeResponse({"version": "0.5.0"}),
                urllib.error.URLError("model service stopped"),
            ],
        ), redirect_stdout(io.StringIO()), redirect_stderr(stderr):
            status = ask.main(["question"])

        self.assertEqual(status, 1)
        self.assertIn("Could not use Ollama", stderr.getvalue())
        self.assertIn("http://localhost:11434/api/chat", stderr.getvalue())
        self.assertIn(ask.DEFAULT_MODEL, stderr.getvalue())

    def test_invalid_runtime_configuration_is_actionable_nonzero(self) -> None:
        stderr = io.StringIO()
        with patch.dict("os.environ", {"OLLAMA_BASE_URL": "   "}, clear=True), patch(
            "ollama_client.urllib.request.urlopen"
        ) as urlopen, redirect_stdout(io.StringIO()), redirect_stderr(stderr):
            status = ask.main(["question"])

        self.assertEqual(status, 2)
        urlopen.assert_not_called()
        self.assertIn("Invalid runtime configuration", stderr.getvalue())
        self.assertIn("OLLAMA_BASE_URL", stderr.getvalue())


if __name__ == "__main__":
    unittest.main()
