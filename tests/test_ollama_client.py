"""Unit tests for the standard-library Ollama API client."""

from __future__ import annotations

import io
import json
import urllib.error
import unittest
from unittest.mock import patch

from ollama_client import (
    OllamaClient,
    OllamaConnectionError,
    OllamaHTTPError,
    OllamaResponseError,
    startup_preflight,
)


class FakeResponse:
    def __init__(self, body: object, *, status: int = 200) -> None:
        if isinstance(body, list):
            self._lines = [json.dumps(item).encode("utf-8") + b"\n" for item in body]
            self._body = b"".join(self._lines)
        elif isinstance(body, bytes):
            self._lines = [body]
            self._body = body
        else:
            self._body = json.dumps(body).encode("utf-8")
            self._lines = [self._body]
        self.status = status

    def __enter__(self) -> "FakeResponse":
        return self

    def __exit__(self, *args: object) -> None:
        return None

    def read(self) -> bytes:
        return self._body

    def __iter__(self):
        return iter(self._lines)


class RecordingOpener:
    def __init__(self, *responses: FakeResponse) -> None:
        self.responses = list(responses)
        self.calls: list[tuple[object, float]] = []

    def __call__(self, request: object, timeout: float) -> FakeResponse:
        self.calls.append((request, timeout))
        return self.responses.pop(0)


class OllamaClientTests(unittest.TestCase):
    def test_all_nonstreaming_operations_build_expected_requests(self) -> None:
        opener = RecordingOpener(
            FakeResponse({"version": "0.5.0"}),
            FakeResponse({"models": [{"name": "llama3.2:3b"}]}),
            FakeResponse({"message": {"content": "answer"}, "done": True}),
            FakeResponse({"embeddings": [[1, 2.5, -3]]}),
            FakeResponse({"status": "success"}),
            FakeResponse({"status": "success"}),
        )
        client = OllamaClient("http://ollama:11434///", 12.5)

        with patch("ollama_client.urllib.request.urlopen", opener):
            self.assertEqual(client.version()["version"], "0.5.0")
            self.assertEqual(client.tags(), {"llama3.2:3b"})
            chat = client.chat(
                "teddy-local", [{"role": "user", "content": "hello"}]
            )
            self.assertEqual(chat["message"]["content"], "answer")
            self.assertEqual(client.embedding("nomic-embed-text", "document"), [1.0, 2.5, -3.0])
            client.pull("llama3.2:3b")
            client.create("teddy-local", "FROM llama3.2:3b")

        self.assertEqual(
            [call[0].full_url for call in opener.calls],
            [
                "http://ollama:11434/api/version",
                "http://ollama:11434/api/tags",
                "http://ollama:11434/api/chat",
                "http://ollama:11434/api/embed",
                "http://ollama:11434/api/pull",
                "http://ollama:11434/api/create",
            ],
        )
        self.assertEqual([call[1] for call in opener.calls], [12.5] * 6)
        self.assertIsNone(opener.calls[0][0].data)
        create_payload = json.loads(opener.calls[-1][0].data)
        self.assertEqual(
            create_payload,
            {
                "model": "teddy-local",
                "modelfile": "FROM llama3.2:3b",
                "stream": False,
            },
        )

    def test_streaming_chat_returns_validated_line_oriented_chunks(self) -> None:
        opener = RecordingOpener(
            FakeResponse(
                [
                    {"message": {"content": "hel"}, "done": False},
                    {"message": {"content": "lo"}, "done": True},
                    {"message": {"content": "ignored"}, "done": False},
                ]
            )
        )
        client = OllamaClient("http://localhost:11434", 30)

        with patch("ollama_client.urllib.request.urlopen", opener):
            chunks = list(
                client.chat(
                    "llama3.2:3b",
                    [{"role": "user", "content": "hi"}],
                    stream=True,
                )
            )

        self.assertEqual(
            [chunk["message"]["content"] for chunk in chunks], ["hel", "lo"]
        )
        payload = json.loads(opener.calls[0][0].data)
        self.assertIs(payload["stream"], True)

    def test_streaming_chat_rejects_malformed_chunks_with_context(self) -> None:
        opener = RecordingOpener(FakeResponse([{"done": False}]))
        client = OllamaClient("http://localhost:11434", 30)

        with patch("ollama_client.urllib.request.urlopen", opener), self.assertRaises(
            OllamaResponseError
        ) as raised:
            list(client.chat("broken-model", [], stream=True))

        self.assertEqual(raised.exception.operation, "chat")
        self.assertEqual(raised.exception.model, "broken-model")
        self.assertEqual(
            raised.exception.endpoint, "http://localhost:11434/api/chat"
        )

    def test_transport_http_json_and_missing_field_failures_are_typed(self) -> None:
        client = OllamaClient("http://localhost:11434", 30)
        endpoint = "http://localhost:11434/api/version"

        with patch(
            "ollama_client.urllib.request.urlopen",
            side_effect=urllib.error.URLError("refused"),
        ), self.assertRaises(OllamaConnectionError) as connection:
            client.version()
        self.assertEqual(connection.exception.operation, "version")
        self.assertEqual(connection.exception.endpoint, endpoint)

        http_error = urllib.error.HTTPError(
            endpoint,
            503,
            "Unavailable",
            {},
            io.BytesIO(b'{"error":"warming up"}'),
        )
        with patch(
            "ollama_client.urllib.request.urlopen", side_effect=http_error
        ), self.assertRaises(OllamaHTTPError) as http:
            client.version()
        self.assertEqual(http.exception.status, 503)
        self.assertIn("warming up", str(http.exception))

        for response in (FakeResponse(b"not-json"), FakeResponse({"ready": True})):
            with self.subTest(body=response._body), patch(
                "ollama_client.urllib.request.urlopen", return_value=response
            ), self.assertRaises(OllamaResponseError):
                client.version()

    def test_model_error_retains_context_without_request_content(self) -> None:
        opener = RecordingOpener(FakeResponse({"message": {}}))
        client = OllamaClient("http://localhost:11434", 30)
        secret_prompt = "private document content"

        with patch("ollama_client.urllib.request.urlopen", opener), self.assertRaises(
            OllamaResponseError
        ) as raised:
            client.chat(
                "missing-model",
                [{"role": "user", "content": secret_prompt}],
                stream=False,
            )

        self.assertEqual(raised.exception.operation, "chat")
        self.assertEqual(raised.exception.model, "missing-model")
        self.assertNotIn(secret_prompt, str(raised.exception))

    def test_immediate_preflight_reports_connection_failure_to_stderr(self) -> None:
        client = OllamaClient("http://offline:11434", 2)
        stderr = io.StringIO()

        with patch(
            "ollama_client.urllib.request.urlopen",
            side_effect=urllib.error.URLError("refused"),
        ):
            ready = startup_preflight(client, stderr=stderr)

        self.assertFalse(ready)
        message = stderr.getvalue()
        self.assertIn("Ollama connection failure", message)
        self.assertIn("version", message)
        self.assertIn("http://offline:11434/api/version", message)

    def test_bounded_preflight_retries_until_version_succeeds(self) -> None:
        client = OllamaClient("http://starting:11434", 30)
        attempts: list[float | None] = []

        def version(*, timeout: float | None = None):
            attempts.append(timeout)
            if len(attempts) < 3:
                raise OllamaConnectionError(
                    "version",
                    "http://starting:11434/api/version",
                    "not ready",
                )
            return {"version": "0.5.0"}

        client.version = version  # type: ignore[method-assign]
        clock = [0, 0, 0, 1, 1, 2]
        with patch("ollama_client.time.monotonic", side_effect=clock), patch(
            "ollama_client.time.sleep"
        ) as sleep:
            ready = client.preflight(wait_seconds=10, retry_interval_seconds=1)

        self.assertTrue(ready)
        self.assertEqual(attempts, [10, 9, 8])
        self.assertEqual(sleep.call_count, 2)


if __name__ == "__main__":
    unittest.main()
