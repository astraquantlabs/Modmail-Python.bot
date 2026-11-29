"""Authenticated HTTP API for the optional isolated runner."""
from __future__ import annotations

import asyncio
import hmac
import os
from dataclasses import asdict, is_dataclass

from aiohttp import web

from runner.api.models import ExecutePayload
from runner.sandbox.engine import ContainerEngine

MAX_CONCURRENT_EXECUTIONS = 2
RUNNER_TOKEN_KEY = web.AppKey("runner_token", str)
ENGINE_KEY = web.AppKey("engine", object)
EXECUTION_SEMAPHORE_KEY = web.AppKey("execution_semaphore", asyncio.Semaphore)


async def health(_request: web.Request) -> web.Response:
    return web.json_response({"status": "ok"})


async def execute(request: web.Request) -> web.Response:
    expected = request.app[RUNNER_TOKEN_KEY]
    authorization = request.headers.get("Authorization", "")
    scheme, _, supplied = authorization.partition(" ")
    if scheme.lower() != "bearer" or not supplied or not hmac.compare_digest(supplied, expected):
        raise web.HTTPUnauthorized(text="Authentication required.")

    try:
        body = await request.json()
        payload = ExecutePayload.parse(body)
    except OverflowError as exc:
        raise web.HTTPRequestEntityTooLarge(max_size=32768, actual_size=32769, text=str(exc)) from exc
    except (ValueError, TypeError) as exc:
        raise web.HTTPBadRequest(text=str(exc)) from exc

    semaphore = request.app[EXECUTION_SEMAPHORE_KEY]
    if semaphore.locked():
        raise web.HTTPTooManyRequests(text="The runner is at its concurrent execution limit. Try again shortly.")
    async with semaphore:
        try:
            result = await request.app[ENGINE_KEY].run(payload.language, payload.source, payload.stdin)
        except Exception as exc:
            # Do not expose engine exceptions, paths, or host runtime diagnostics.
            raise web.HTTPServiceUnavailable(text="Execution service is temporarily unavailable.") from exc
    return web.json_response(asdict(result) if is_dataclass(result) else result)


def create_app(token: str, engine=None) -> web.Application:
    if not isinstance(token, str) or len(token) < 32:
        raise ValueError("RUNNER_API_TOKEN must contain at least 32 characters.")
    app = web.Application(client_max_size=64 * 1024)
    app[RUNNER_TOKEN_KEY] = token
    app[ENGINE_KEY] = engine or ContainerEngine()
    app[EXECUTION_SEMAPHORE_KEY] = asyncio.Semaphore(MAX_CONCURRENT_EXECUTIONS)
    app.router.add_get("/health", health)
    app.router.add_post("/v1/execute", execute)
    return app


def main() -> None:
    token = os.environ.get("RUNNER_API_TOKEN", "")
    app = create_app(token)
    web.run_app(app, host=os.environ.get("RUNNER_HOST", "0.0.0.0"), port=int(os.environ.get("RUNNER_PORT", "8081")))


if __name__ == "__main__":
    main()
