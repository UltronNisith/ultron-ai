"""Standard-library client for the Ollama HTTP API."""

from __future__ import annotations

import json
import math
import socket
import sys
import time
import urllib.error
import urllib.request
from collections.abc import Iterator, Sequence
from typing import Any, TextIO


class OllamaError(RuntimeError):
    """Base class for Ollama failures with safe request context."""

    def __init__(
        self,
        operation: str,
        endpoint: str,
        detail: str,
        *,
        model: str | None = None,
    ) -> None:
        self.operation = operation
        self.endpoint = endpoint
        self.model = model
        self.detail = detail
        context = f"{operation} failed at {endpoint}"
        if model is not None:
            context += f" for model {model}"
        super().__init__(f"{context}: {detail}")


# A descriptive alias for callers that prefer the longer public name.
OllamaClientError = OllamaError


class OllamaConnectionError(OllamaError):
    """Raised when the Ollama endpoint cannot be reached."""


class OllamaTimeoutError(OllamaConnectionError):
    """Raised when an Ollama request times out."""


class OllamaHTTPError(OllamaError):
    """Raised when Ollama returns a non-successful HTTP status."""

    def __init__(
        self,
        operation: str,
        endpoint: str,
        status: int,
        detail: str,
        *,
        model: str | None = None,
    ) -> None:
        self.status = status
        super().__init__(
            operation,
            endpoint,
            f"HTTP {status}: {detail}",
            model=model,
        )


class OllamaResponseError(OllamaError):
    """Raised when Ollama returns malformed or incomplete JSON."""


class OllamaClient:
    """A small JSON client for the Ollama API using only ``urllib``."""

    def __init__(self, base_url: str, timeout_seconds: float) -> None:
        normalized = base_url.rstrip("/")
        if not normalized:
            raise ValueError("base_url must not be empty")
        if not math.isfinite(timeout_seconds) or timeout_seconds <= 0:
            raise ValueError("timeout_seconds must be a finite positive number")
        self.base_url = normalized
        self.timeout_seconds = float(timeout_seconds)

    def endpoint(self, operation: str) -> str:
        """Build an API endpoint beneath the configured base URL."""

        path = operation.strip("/")
        if not path:
            raise ValueError("operation must not be empty")
        return f"{self.base_url}/api/{path}"

    def version(self, *, timeout: float | None = None) -> dict[str, Any]:
        """Return the validated Ollama version response."""

        result = self._request_json("version", timeout=timeout)
        if not isinstance(result.get("version"), str) or not result["version"]:
            raise self._response_error(
                "version", self.endpoint("version"), "missing string field 'version'"
            )
        return result

    def tags(self) -> set[str]:
        """Return the model names in Ollama's tags response."""

        endpoint = self.endpoint("tags")
        result = self._request_json("tags")
        models = result.get("models")
        if not isinstance(models, list):
            raise self._response_error("tags", endpoint, "missing list field 'models'")

        names: set[str] = set()
        for position, item in enumerate(models):
            if not isinstance(item, dict):
                raise self._response_error(
                    "tags", endpoint, f"models[{position}] must be an object"
                )
            name = item.get("name") or item.get("model")
            if not isinstance(name, str) or not name:
                raise self._response_error(
                    "tags",
                    endpoint,
                    f"models[{position}] is missing a model name",
                )
            names.add(name)
        return names

    def chat(
        self,
        model: str,
        messages: Sequence[dict[str, str]],
        stream: bool = False,
    ) -> dict[str, Any] | Iterator[dict[str, Any]]:
        """Send a chat request, returning one response or validated JSON chunks."""

        payload = {"model": model, "messages": list(messages), "stream": stream}
        if stream:
            return self._stream_chat(model, payload)

        endpoint = self.endpoint("chat")
        result = self._request_json("chat", payload, model=model)
        self._validate_chat_chunk(result, endpoint, model)
        return result

    def embedding(self, model: str, text: str) -> list[float]:
        """Create and return one embedding vector for *text*."""

        endpoint = self.endpoint("embed")
        result = self._request_json(
            "embed", {"model": model, "input": text}, model=model
        )
        embeddings = result.get("embeddings")
        if not isinstance(embeddings, list) or not embeddings:
            raise self._response_error(
                "embed", endpoint, "missing nonempty list field 'embeddings'", model
            )
        vector = embeddings[0]
        if not isinstance(vector, list) or not all(
            isinstance(value, (int, float)) and not isinstance(value, bool)
            for value in vector
        ):
            raise self._response_error(
                "embed", endpoint, "embeddings[0] must be a numeric list", model
            )
        return [float(value) for value in vector]

    def embed(self, model: str, text: str) -> list[float]:
        """Alias for :meth:`embedding` matching the Ollama endpoint name."""

        return self.embedding(model, text)

    def pull(self, model: str) -> None:
        """Ensure *model* is downloaded using a non-streaming request."""

        result = self._request_json(
            "pull", {"model": model, "stream": False}, model=model
        )
        self._validate_completion("pull", result, model)

    def create(self, model: str, modelfile: str) -> None:
        """Create *model* from the supplied Modelfile content."""

        result = self._request_json(
            "create",
            {"model": model, "modelfile": modelfile, "stream": False},
            model=model,
        )
        self._validate_completion("create", result, model)

    def preflight(
        self,
        *,
        wait_seconds: float = 0.0,
        retry_interval_seconds: float = 0.5,
        stderr: TextIO | None = None,
    ) -> bool:
        """Check API startup readiness once or until a bounded deadline."""

        return startup_preflight(
            self,
            wait_seconds=wait_seconds,
            retry_interval_seconds=retry_interval_seconds,
            stderr=stderr,
        )

    def _stream_chat(
        self, model: str, payload: dict[str, Any]
    ) -> Iterator[dict[str, Any]]:
        endpoint = self.endpoint("chat")
        for chunk in self._request_json_lines("chat", payload, model=model):
            self._validate_chat_chunk(chunk, endpoint, model)
            yield chunk
            if chunk.get("done") is True:
                break

    def _validate_chat_chunk(
        self, result: dict[str, Any], endpoint: str, model: str
    ) -> None:
        message = result.get("message")
        if not isinstance(message, dict):
            raise self._response_error(
                "chat", endpoint, "missing object field 'message'", model
            )
        if not isinstance(message.get("content"), str):
            raise self._response_error(
                "chat", endpoint, "missing string field 'message.content'", model
            )
        if "done" in result and not isinstance(result["done"], bool):
            raise self._response_error(
                "chat", endpoint, "field 'done' must be boolean", model
            )

    def _validate_completion(
        self, operation: str, result: dict[str, Any], model: str
    ) -> None:
        status = result.get("status")
        if not isinstance(status, str):
            raise self._response_error(
                operation,
                self.endpoint(operation),
                "missing string field 'status'",
                model,
            )
        if status.lower() != "success":
            raise self._response_error(
                operation,
                self.endpoint(operation),
                f"operation ended with status {status!r}",
                model,
            )

    def _request_json(
        self,
        operation: str,
        payload: dict[str, Any] | None = None,
        *,
        model: str | None = None,
        timeout: float | None = None,
    ) -> dict[str, Any]:
        endpoint = self.endpoint(operation)
        request = self._build_request(endpoint, payload)
        try:
            with urllib.request.urlopen(
                request, timeout=self._timeout(timeout)
            ) as response:
                self._check_status(response, operation, endpoint, model)
                raw = response.read()
        except urllib.error.HTTPError as error:
            raise self._http_error(operation, endpoint, error, model) from error
        except (TimeoutError, socket.timeout) as error:
            raise OllamaTimeoutError(
                operation, endpoint, "request timed out", model=model
            ) from error
        except urllib.error.URLError as error:
            detail = self._safe_detail(error.reason, "connection failed")
            raise OllamaConnectionError(
                operation, endpoint, detail, model=model
            ) from error
        except OSError as error:
            detail = self._safe_detail(error, "connection failed")
            raise OllamaConnectionError(
                operation, endpoint, detail, model=model
            ) from error
        return self._decode_object(raw, operation, endpoint, model)

    def _request_json_lines(
        self,
        operation: str,
        payload: dict[str, Any],
        *,
        model: str | None = None,
    ) -> Iterator[dict[str, Any]]:
        endpoint = self.endpoint(operation)
        request = self._build_request(endpoint, payload)
        try:
            with urllib.request.urlopen(
                request, timeout=self.timeout_seconds
            ) as response:
                self._check_status(response, operation, endpoint, model)
                for line_number, raw in enumerate(response, start=1):
                    if not raw.strip():
                        continue
                    yield self._decode_object(
                        raw,
                        operation,
                        endpoint,
                        model,
                        location=f"stream line {line_number}",
                    )
        except urllib.error.HTTPError as error:
            raise self._http_error(operation, endpoint, error, model) from error
        except (TimeoutError, socket.timeout) as error:
            raise OllamaTimeoutError(
                operation, endpoint, "request timed out", model=model
            ) from error
        except urllib.error.URLError as error:
            detail = self._safe_detail(error.reason, "connection failed")
            raise OllamaConnectionError(
                operation, endpoint, detail, model=model
            ) from error
        except OSError as error:
            detail = self._safe_detail(error, "connection failed")
            raise OllamaConnectionError(
                operation, endpoint, detail, model=model
            ) from error

    @staticmethod
    def _build_request(
        endpoint: str, payload: dict[str, Any] | None
    ) -> urllib.request.Request:
        data = None if payload is None else json.dumps(payload).encode("utf-8")
        headers = {"Accept": "application/json"}
        if data is not None:
            headers["Content-Type"] = "application/json"
        return urllib.request.Request(endpoint, data=data, headers=headers)

    def _check_status(
        self,
        response: Any,
        operation: str,
        endpoint: str,
        model: str | None,
    ) -> None:
        status = getattr(response, "status", None)
        if status is None and hasattr(response, "getcode"):
            status = response.getcode()
        if status is not None and not 200 <= int(status) < 300:
            raise OllamaHTTPError(
                operation,
                endpoint,
                int(status),
                "request was rejected",
                model=model,
            )

    def _http_error(
        self,
        operation: str,
        endpoint: str,
        error: urllib.error.HTTPError,
        model: str | None,
    ) -> OllamaHTTPError:
        detail = self._safe_detail(error.reason, "request was rejected")
        try:
            raw = error.read()
            parsed = json.loads(raw.decode("utf-8"))
            if isinstance(parsed, dict) and isinstance(parsed.get("error"), str):
                detail = self._safe_detail(parsed["error"], detail)
        except (OSError, UnicodeDecodeError, json.JSONDecodeError):
            pass
        return OllamaHTTPError(
            operation, endpoint, error.code, detail, model=model
        )

    def _decode_object(
        self,
        raw: bytes,
        operation: str,
        endpoint: str,
        model: str | None,
        *,
        location: str = "response",
    ) -> dict[str, Any]:
        try:
            result = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as error:
            raise self._response_error(
                operation, endpoint, f"malformed JSON in {location}", model
            ) from error
        if not isinstance(result, dict):
            raise self._response_error(
                operation, endpoint, f"{location} must be a JSON object", model
            )
        if isinstance(result.get("error"), str):
            raise self._response_error(
                operation,
                endpoint,
                f"server reported: {self._safe_detail(result['error'], 'API error')}",
                model,
            )
        return result

    @staticmethod
    def _safe_detail(value: object, fallback: str) -> str:
        text = " ".join(str(value).split())
        return text[:500] if text else fallback

    @staticmethod
    def _response_error(
        operation: str,
        endpoint: str,
        detail: str,
        model: str | None = None,
    ) -> OllamaResponseError:
        return OllamaResponseError(operation, endpoint, detail, model=model)

    def _timeout(self, timeout: float | None) -> float:
        if timeout is None:
            return self.timeout_seconds
        if not math.isfinite(timeout) or timeout <= 0:
            raise ValueError("timeout must be a finite positive number")
        return min(float(timeout), self.timeout_seconds)


def startup_preflight(
    client: OllamaClient,
    *,
    wait_seconds: float = 0.0,
    retry_interval_seconds: float = 0.5,
    stderr: TextIO | None = None,
) -> bool:
    """Report startup readiness to stderr after one attempt or bounded retries.

    A zero wait performs exactly one request. A positive wait retries failed
    version requests until one succeeds or the elapsed deadline is reached.
    """

    if not math.isfinite(wait_seconds) or wait_seconds < 0:
        raise ValueError("wait_seconds must be finite and nonnegative")
    if not math.isfinite(retry_interval_seconds) or retry_interval_seconds <= 0:
        raise ValueError("retry_interval_seconds must be finite and positive")

    error_stream = sys.stderr if stderr is None else stderr
    deadline = time.monotonic() + wait_seconds
    last_error: OllamaError | None = None

    while True:
        remaining = deadline - time.monotonic()
        request_timeout = None
        if wait_seconds > 0:
            request_timeout = min(client.timeout_seconds, max(remaining, 0.001))
        try:
            client.version(timeout=request_timeout)
            return True
        except OllamaError as error:
            last_error = error

        remaining = deadline - time.monotonic()
        if wait_seconds == 0 or remaining <= 0:
            break
        time.sleep(min(retry_interval_seconds, remaining))

    assert last_error is not None
    if isinstance(last_error, OllamaConnectionError):
        heading = "Ollama connection failure"
    else:
        heading = "Ollama startup preflight failed"
    print(
        f"{heading} during {last_error.operation} at "
        f"{last_error.endpoint}: {last_error.detail}",
        file=error_stream,
    )
    return False
