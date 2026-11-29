"""Authenticated HTTP adapter for external services implementing the runner contract."""
from __future__ import annotations

import asyncio
import json
from urllib.parse import urlsplit, urlunsplit

import aiohttp

from bot.services.programming.providers.base import (
    EXECUTION_STATUSES,
    SUPPORTED_LANGUAGES,
    ExecutionRequest,
    ExecutionResult,
    ProviderError,
)

MAX_RESPONSE_BYTES = 1_048_576


class ExternalAPIProvider:
    """Call an HTTPS execution service using the normalized JSON contract."""

    def __init__(self, session, endpoint: str, token: str, timeout: float = 20.0):
        if not isinstance(endpoint, str) or not endpoint.strip():
            raise ValueError("execution provider endpoint is required")
        parsed = urlsplit(endpoint.strip())
        if (
            parsed.scheme.lower() != "https"
            or not parsed.hostname
            or parsed.username is not None
            or parsed.password is not None
            or parsed.query
            or parsed.fragment
        ):
            raise ValueError("external execution provider endpoint must be a clean HTTPS URL")
        if not isinstance(token, str) or not token.strip() or any(char.isspace() for char in token.strip()):
            raise ValueError("execution provider bearer token must be a non-empty token without whitespace")
        if isinstance(timeout, bool) or not isinstance(timeout, (int, float)) or timeout <= 0:
            raise ValueError("execution provider timeout must be positive")

        self.session = session
        self.endpoint = urlunsplit((parsed.scheme, parsed.netloc, parsed.path.rstrip("/"), "", ""))
        self.token = token.strip()
        self.timeout = float(timeout)

    async def execute(self, request: ExecutionRequest) -> ExecutionResult:
        if not isinstance(request.language, str) or request.language not in SUPPORTED_LANGUAGES:
            raise ProviderError("unsupported_language", "That programming language is not supported.")
        if not isinstance(request.source, str) or not isinstance(request.stdin, str):
            raise ProviderError("invalid_request", "Source code and standard input must be text.")

        url = f"{self.endpoint}/v1/execute"
        timeout = aiohttp.ClientTimeout(total=self.timeout, connect=min(self.timeout, 10.0))
        try:
            async with self.session.post(
                url,
                json={"language": request.language, "source": request.source, "stdin": request.stdin},
                headers={"Authorization": f"Bearer {self.token}", "Accept": "application/json"},
                timeout=timeout,
            ) as response:
                if response.status in {401, 403}:
                    raise ProviderError("authentication", "The execution provider rejected its configured credentials.")
                if response.status == 429:
                    raise ProviderError("rate_limited", "The execution provider is temporarily rate limiting requests.")
                if response.status >= 500:
                    raise ProviderError("unavailable", "The execution provider is temporarily unavailable.")
                if response.status != 200:
                    raise ProviderError("request_failed", f"The execution provider returned HTTP {response.status}.")
                reader = getattr(response, "content", response)
                raw = await reader.read(MAX_RESPONSE_BYTES + 1)
        except asyncio.TimeoutError as exc:
            raise ProviderError("timeout", "The execution provider request timed out.") from exc
        except aiohttp.ClientError as exc:
            raise ProviderError("unavailable", "The execution provider could not be reached.") from exc

        if len(raw) > MAX_RESPONSE_BYTES:
            raise ProviderError("invalid_response", "The execution provider response exceeded the size limit.")
        try:
            payload = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ProviderError("invalid_response", "The execution provider returned invalid JSON.") from exc
        if not isinstance(payload, dict):
            raise ProviderError("invalid_response", "The execution provider returned an invalid response shape.")

        status = payload.get("status")
        stdout = payload.get("stdout")
        stderr = payload.get("stderr")
        duration_ms = payload.get("duration_ms")
        exit_code = payload.get("exit_code")
        if (
            not isinstance(status, str)
            or status not in EXECUTION_STATUSES
            or not isinstance(stdout, str)
            or not isinstance(stderr, str)
            or (duration_ms is not None and (type(duration_ms) is not int or duration_ms < 0))
            or (exit_code is not None and type(exit_code) is not int)
        ):
            raise ProviderError("invalid_response", "The execution provider returned invalid result fields.")
        return ExecutionResult(status, stdout, stderr, duration_ms, exit_code)
