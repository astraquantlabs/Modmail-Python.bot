import asyncio
import json

import aiohttp
import pytest

from bot.services.programming.providers.base import (
    ExecutionRequest,
    ExecutionResult,
    ProviderError,
)
from bot.services.programming.providers.external import ExternalAPIProvider


class FakeResponse:
    def __init__(self, status=200, body=None):
        self.status = status
        self.body = body if isinstance(body, bytes) else json.dumps(body).encode()
        self.content = self

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, traceback):
        return False

    async def read(self, size=-1):
        return self.body if size < 0 else self.body[:size]


class FakeSession:
    def __init__(self, response=None, error=None):
        self.response = response
        self.error = error
        self.request = None

    def post(self, url, **kwargs):
        self.request = (url, kwargs)
        if self.error is not None:
            raise self.error
        return self.response


def test_execution_request_and_result_are_explicit_immutable_values():
    request = ExecutionRequest(language="python", source="print(1)", stdin="")
    result = ExecutionResult(
        status="completed", stdout="1\n", stderr="", duration_ms=12, exit_code=0
    )

    assert request.language == "python"
    assert result.stdout == "1\n"
    with pytest.raises((AttributeError, TypeError)):
        request.language = "javascript"


def test_external_provider_normalizes_a_valid_response_and_preserves_endpoint_prefix():
    session = FakeSession(FakeResponse(body={
        "status": "completed",
        "stdout": "hello\n",
        "stderr": "",
        "duration_ms": 18,
        "exit_code": 0,
    }))
    provider = ExternalAPIProvider(
        session, "https://runner.example.test/api", "secret-token"
    )

    result = asyncio.run(provider.execute(
        ExecutionRequest("python", "print('hello')", "")
    ))

    assert result == ExecutionResult("completed", "hello\n", "", 18, 0)
    url, request = session.request
    assert url == "https://runner.example.test/api/v1/execute"
    assert request["json"] == {
        "language": "python",
        "source": "print('hello')",
        "stdin": "",
    }
    assert request["headers"]["Authorization"] == "Bearer secret-token"


def test_external_provider_rejects_unsupported_languages_before_network_io():
    session = FakeSession(FakeResponse(body={}))
    provider = ExternalAPIProvider(session, "https://runner.example.test", "secret")

    with pytest.raises(ProviderError) as error:
        asyncio.run(provider.execute(ExecutionRequest("bash", "echo hi", "")))

    assert error.value.code == "unsupported_language"
    assert session.request is None


def test_external_provider_rejects_malformed_response_fields():
    session = FakeSession(FakeResponse(body={
        "status": "completed",
        "stdout": 123,
        "stderr": "",
        "duration_ms": 1,
        "exit_code": 0,
    }))
    provider = ExternalAPIProvider(session, "https://runner.example.test", "secret")

    with pytest.raises(ProviderError) as error:
        asyncio.run(provider.execute(ExecutionRequest("python", "pass", "")))

    assert error.value.code == "invalid_response"


def test_external_provider_rejects_unknown_status_and_non_json_response():
    for body in (
        {"status": "mystery", "stdout": "", "stderr": "", "duration_ms": 1, "exit_code": 0},
        b"not-json",
    ):
        session = FakeSession(FakeResponse(body=body))
        provider = ExternalAPIProvider(session, "https://runner.example.test", "secret")
        with pytest.raises(ProviderError) as error:
            asyncio.run(provider.execute(ExecutionRequest("python", "pass", "")))
        assert error.value.code == "invalid_response"


def test_external_provider_maps_auth_rate_limit_and_server_errors():
    for status, expected in ((401, "authentication"), (403, "authentication"),
                             (429, "rate_limited"), (503, "unavailable")):
        session = FakeSession(FakeResponse(status=status, body={"message": "failure"}))
        provider = ExternalAPIProvider(session, "https://runner.example.test", "secret")
        with pytest.raises(ProviderError) as error:
            asyncio.run(provider.execute(ExecutionRequest("python", "pass", "")))
        assert error.value.code == expected


def test_external_provider_maps_timeouts_and_does_not_leak_credentials():
    session = FakeSession(error=asyncio.TimeoutError("request timeout"))
    provider = ExternalAPIProvider(session, "https://runner.example.test", "top-secret")

    with pytest.raises(ProviderError) as error:
        asyncio.run(provider.execute(ExecutionRequest("python", "pass", "")))

    assert error.value.code == "timeout"
    assert "top-secret" not in str(error.value)


def test_external_provider_rejects_non_https_or_credential_bearing_urls():
    for endpoint in (
        "http://runner.example.test",
        "https://user:password@runner.example.test",
        "https://runner.example.test/path?token=secret",
    ):
        with pytest.raises(ValueError):
            ExternalAPIProvider(FakeSession(), endpoint, "secret")


def test_external_provider_rejects_oversized_response_bodies():
    from bot.services.programming.providers.external import MAX_RESPONSE_BYTES

    session = FakeSession(FakeResponse(body=b"x" * (MAX_RESPONSE_BYTES + 1)))
    provider = ExternalAPIProvider(session, "https://runner.example.test", "secret")

    with pytest.raises(ProviderError) as error:
        asyncio.run(provider.execute(ExecutionRequest("python", "pass", "")))

    assert error.value.code == "invalid_response"


def test_external_provider_maps_connection_failures_without_leaking_credentials():
    session = FakeSession(error=aiohttp.ClientConnectionError("connection refused"))
    provider = ExternalAPIProvider(session, "https://runner.example.test", "top-secret")

    with pytest.raises(ProviderError) as error:
        asyncio.run(provider.execute(ExecutionRequest("python", "pass", "")))

    assert error.value.code == "unavailable"
    assert "top-secret" not in str(error.value)
