import asyncio
import json

from aiohttp.test_utils import TestClient, TestServer

from runner.api.main import create_app


TOKEN = "secret-key-0123456789abcdef0123456789abcdef"


class FakeEngine:
    def __init__(self):
        self.calls = []

    async def run(self, language, source, stdin, limits=None):
        self.calls.append((language, source, stdin, limits))
        return {
            "status": "completed",
            "stdout": "hello\\n",
            "stderr": "",
            "duration_ms": 7,
            "exit_code": 0,
        }


def request(app, method, path, **kwargs):
    async def run():
        async with TestClient(TestServer(app)) as client:
            response = await client.request(method, path, **kwargs)
            raw = await response.text()
            try:
                body = json.loads(raw)
            except json.JSONDecodeError:
                body = raw
            return response.status, body
    return asyncio.run(run())


def test_health_endpoint_is_public_and_contains_only_readiness():
    response = request(create_app(TOKEN, FakeEngine()), "GET", "/health")

    assert response == (200, {"status": "ok"})


def test_execute_requires_bearer_authentication():
    response = request(
        create_app(TOKEN, FakeEngine()), "POST", "/v1/execute",
        json={"language": "python", "source": "print(1)", "stdin": ""},
    )

    assert response[0] == 401


def test_execute_rejects_invalid_token_without_calling_engine():
    engine = FakeEngine()
    response = request(
        create_app(TOKEN, engine), "POST", "/v1/execute",
        headers={"Authorization": "Bearer wrong"},
        json={"language": "python", "source": "print(1)", "stdin": ""},
    )

    assert response[0] == 401
    assert engine.calls == []


def test_execute_validates_payload_and_returns_normalized_contract():
    engine = FakeEngine()
    response = request(
        create_app(TOKEN, engine), "POST", "/v1/execute",
        headers={"Authorization": f"Bearer {TOKEN}"},
        json={"language": "python", "source": "print('hello')", "stdin": ""},
    )

    assert response == (200, {
        "status": "completed",
        "stdout": "hello\\n",
        "stderr": "",
        "duration_ms": 7,
        "exit_code": 0,
    })
    assert engine.calls[0][:3] == ("python", "print('hello')", "")


def test_execute_rejects_oversized_and_invalid_payloads_before_engine():
    engine = FakeEngine()
    headers = {"Authorization": f"Bearer {TOKEN}"}
    oversized = request(
        create_app(TOKEN, engine), "POST", "/v1/execute", headers=headers,
        json={"language": "python", "source": "x" * 32769, "stdin": ""},
    )
    invalid = request(
        create_app(TOKEN, engine), "POST", "/v1/execute", headers=headers,
        json={"language": "bash", "source": "echo unsafe", "stdin": ""},
    )

    assert oversized[0] == 413
    assert invalid[0] == 400
    assert engine.calls == []



def test_runner_rejects_short_api_tokens():
    import pytest

    with pytest.raises(ValueError):
        create_app("too-short", FakeEngine())


def test_runner_rejects_excess_concurrent_requests():
    class BlockingEngine:
        def __init__(self):
            self.started = 0
            self.release = asyncio.Event()

        async def run(self, language, source, stdin):
            self.started += 1
            await self.release.wait()
            return {
                "status": "completed", "stdout": "", "stderr": "",
                "duration_ms": 1, "exit_code": 0,
            }

    async def exercise():
        engine = BlockingEngine()
        app = create_app(TOKEN, engine)
        async with TestClient(TestServer(app)) as client:
            headers = {"Authorization": f"Bearer {TOKEN}"}
            payload = {"language": "python", "source": "pass", "stdin": ""}
            running = [
                asyncio.create_task(client.post("/v1/execute", headers=headers, json=payload))
                for _ in range(2)
            ]
            for _ in range(100):
                if engine.started == 2:
                    break
                await asyncio.sleep(0.001)
            assert engine.started == 2
            rejected = await client.post("/v1/execute", headers=headers, json=payload)
            engine.release.set()
            completed = await asyncio.gather(*running)
            return rejected.status, [response.status for response in completed]

    rejected, completed = asyncio.run(exercise())
    assert rejected == 429
    assert completed == [200, 200]


def test_execute_rejects_oversized_stdin_before_engine():
    engine = FakeEngine()
    response = request(
        create_app(TOKEN, engine), "POST", "/v1/execute",
        headers={"Authorization": f"Bearer {TOKEN}"},
        json={"language": "python", "source": "print(input())", "stdin": "x" * 16385},
    )

    assert response[0] == 413
    assert engine.calls == []
