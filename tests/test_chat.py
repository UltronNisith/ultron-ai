"""Focused unit tests for the runtime-configured interactive chat workflow."""

from __future__ import annotations

import io
import json
import sys
import unittest
import urllib.error
from contextlib import redirect_stderr, redirect_stdout
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, Mock, patch

import chat
from ollama_client import OllamaConnectionError


class RecordingClient:
    def __init__(self) -> None:
        self.preflight_calls = 0
        self.chat_calls: list[tuple[str, list[dict[str, str]], bool]] = []

    def preflight(self) -> bool:
        self.preflight_calls += 1
        return True

    def chat(self, model, messages, stream=False):
        snapshot = [dict(message) for message in messages]
        self.chat_calls.append((model, snapshot, stream))
        return iter(
            [
                {"message": {"content": "complete answer"}, "done": True},
            ]
        )


class FailingStreamingClient(RecordingClient):
    def chat(self, model, messages, stream=False):
        snapshot = [dict(message) for message in messages]
        self.chat_calls.append((model, snapshot, stream))

        def chunks():
            yield {"message": {"content": "incomplete"}, "done": False}
            raise OllamaConnectionError(
                "chat",
                "http://offline:11434/api/chat",
                "connection lost",
                model=model,
            )

        return chunks()


class ChatTests(unittest.TestCase):
    def test_save_conversation_uses_atomic_sibling_replacement(self) -> None:
        messages = [{"role": "user", "content": "héllo"}]
        timestamp = datetime(2025, 2, 3, 4, 5, 6)
        output_dir = Path("C:/configured-outputs")
        temporary = output_dir / ".chat-20250203-040506.json.random.tmp"
        expected_output = output_dir / "chat-20250203-040506.json"
        handle = MagicMock()
        handle.name = str(temporary)
        handle.fileno.return_value = 42
        context = MagicMock()
        context.__enter__.return_value = handle

        with patch.object(Path, "mkdir", autospec=True) as mkdir, patch.object(
            chat.tempfile, "NamedTemporaryFile", return_value=context
        ) as named_temporary, patch.object(
            chat.os, "fsync"
        ) as fsync, patch.object(
            Path, "replace", autospec=True
        ) as replace, patch.object(
            Path, "unlink", autospec=True
        ) as unlink:
            output = chat.save_conversation(
                output_dir, messages, timestamp=timestamp
            )

        self.assertEqual(output, expected_output)
        mkdir.assert_called_once_with(output_dir, parents=True, exist_ok=True)
        named_temporary.assert_called_once_with(
            mode="w",
            encoding="utf-8",
            dir=output_dir,
            prefix=".chat-20250203-040506.json.",
            suffix=".tmp",
            delete=False,
        )
        serialized = "".join(call.args[0] for call in handle.write.call_args_list)
        self.assertEqual(json.loads(serialized), messages)
        handle.flush.assert_called_once_with()
        fsync.assert_called_once_with(42)
        replace.assert_called_once_with(temporary, expected_output)
        unlink.assert_called_once_with(temporary, missing_ok=True)

    def test_startup_preflight_fails_before_prompting(self) -> None:
        config = SimpleNamespace(
            ollama_base_url="http://offline:11434",
            request_timeout_seconds=1.0,
            outputs_dir=Path("unused"),
        )
        prompt = Mock()
        stderr = io.StringIO()

        with patch.object(chat, "load_runtime_config", return_value=config), patch(
            "ollama_client.urllib.request.urlopen",
            side_effect=urllib.error.URLError("refused"),
        ), patch("builtins.input", prompt), patch.object(
            sys, "argv", ["chat.py"]
        ), redirect_stderr(stderr), self.assertRaises(SystemExit) as raised:
            chat.main()

        self.assertEqual(raised.exception.code, 1)
        prompt.assert_not_called()
        self.assertIn("Ollama connection failure", stderr.getvalue())
        self.assertIn("http://offline:11434/api/version", stderr.getvalue())

    def test_mid_session_failure_rolls_back_user_and_incomplete_reply(self) -> None:
        config = SimpleNamespace(
            ollama_base_url="http://offline:11434",
            request_timeout_seconds=2.0,
            outputs_dir=Path("C:/host-visible-outputs"),
        )
        client = FailingStreamingClient()
        stdout = io.StringIO()
        stderr = io.StringIO()
        saved_messages: list[list[dict[str, str]]] = []

        def record_save(output_dir, messages):
            self.assertEqual(output_dir, config.outputs_dir)
            saved_messages.append([dict(message) for message in messages])
            return output_dir / "chat-saved.json"

        with patch.object(
            chat, "load_runtime_config", return_value=config
        ), patch.object(chat, "OllamaClient", return_value=client), patch.object(
            chat, "HERE", Path("C:/source-without-prompt")
        ), patch.object(
            chat, "save_conversation", side_effect=record_save
        ), patch.object(
            sys, "argv", ["chat.py"]
        ), patch(
            "builtins.input",
            side_effect=["pending private question", "/save", "/bye"],
        ), redirect_stdout(stdout), redirect_stderr(stderr):
            chat.main()

        self.assertEqual(saved_messages, [[]])
        self.assertEqual(client.preflight_calls, 1)
        self.assertEqual(client.chat_calls[0][0], chat.DEFAULT_MODEL)
        self.assertTrue(client.chat_calls[0][2])
        self.assertIn("incomplete", stdout.getvalue())
        self.assertIn("connection lost", stderr.getvalue())
        self.assertNotIn("pending private question", stderr.getvalue())

    def test_model_argument_and_existing_interactive_commands_are_preserved(self) -> None:
        config = SimpleNamespace(
            ollama_base_url="http://configured:11434",
            request_timeout_seconds=7.0,
            outputs_dir=Path("C:/host-visible-outputs"),
        )
        client = RecordingClient()
        saved_messages: list[list[dict[str, str]]] = []

        def record_save(output_dir, messages):
            self.assertEqual(output_dir, config.outputs_dir)
            saved_messages.append([dict(message) for message in messages])
            return output_dir / "chat-saved.json"

        with patch.object(
            chat, "load_runtime_config", return_value=config
        ), patch.object(chat, "OllamaClient", return_value=client) as client_type, patch.object(
            chat, "HERE", Path("C:/source-without-prompt")
        ), patch.object(
            chat, "save_conversation", side_effect=record_save
        ), patch.object(
            sys, "argv", ["chat.py", "--model", "argument-model"]
        ), patch(
            "builtins.input",
            side_effect=[
                "first question",
                "/model switched-model",
                "second question",
                "/clear",
                "/save",
                "/bye",
            ],
        ), redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            chat.main()

        client_type.assert_called_once_with("http://configured:11434", 7.0)
        self.assertEqual(client.preflight_calls, 1)
        self.assertEqual(
            [call[0] for call in client.chat_calls],
            ["argument-model", "switched-model"],
        )
        self.assertTrue(all(call[2] for call in client.chat_calls))
        self.assertEqual(saved_messages, [[]])


if __name__ == "__main__":
    unittest.main()
