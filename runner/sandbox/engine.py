"""Disposable Docker execution engine with fixed hard ceilings."""
from __future__ import annotations

import asyncio
import json
import logging
import uuid
from dataclasses import dataclass
from typing import Any

from runner.api.models import ExecutionResult
from runner.api.models import MAX_SOURCE_BYTES, MAX_STDIN_BYTES
from runner.sandbox.languages import build_container_command

log = logging.getLogger(__name__)
MAX_OUTPUT_BYTES = 16 * 1024
MAX_WRAPPER_BYTES = 64 * 1024


@dataclass(frozen=True)
class ExecutionLimits:
    memory_mb: int
    wall_seconds: int = 10
    cpu_cores: int = 1
    pids: int = 64
    output_bytes: int = MAX_OUTPUT_BYTES
    source_bytes: int = MAX_SOURCE_BYTES
    stdin_bytes: int = MAX_STDIN_BYTES

    @classmethod
    def for_language(cls, language: str) -> "ExecutionLimits":
        if language not in {"python", "javascript", "c", "cpp", "java"}:
            raise ValueError("Unsupported programming language.")
        return cls(memory_mb=512 if language == "java" else 256)


class ContainerEngine:
    """Run a single request in a fresh network-disabled container."""

    def __init__(self, docker_binary: str = "docker", timeout_seconds: float = 10.0):
        self.docker_binary = docker_binary
        self.timeout_seconds = min(max(float(timeout_seconds), 0.1), 10.0)

    async def _cleanup(self, container_name: str) -> None:
        try:
            process = await asyncio.create_subprocess_exec(
                self.docker_binary, "rm", "-f", container_name,
                stdout=asyncio.subprocess.DEVNULL,
                stderr=asyncio.subprocess.DEVNULL,
            )
            await asyncio.wait_for(process.wait(), timeout=3.0)
        except (OSError, asyncio.TimeoutError):
            log.warning("Runner container cleanup command did not complete.")

    async def run(self, language: str, source: str, stdin: str, limits: ExecutionLimits | None = None) -> ExecutionResult:
        if not isinstance(source, str) or not isinstance(stdin, str):
            raise ValueError("Source and stdin must be text.")
        hard_limits = ExecutionLimits.for_language(language)
        if limits is None:
            limits = hard_limits
        else:
            # Caller-supplied values can tighten limits, never raise the global ceilings.
            limits = ExecutionLimits(
                memory_mb=min(hard_limits.memory_mb, max(1, int(limits.memory_mb))),
                wall_seconds=min(hard_limits.wall_seconds, max(1, int(limits.wall_seconds))),
                cpu_cores=min(hard_limits.cpu_cores, max(1, int(limits.cpu_cores))),
                pids=min(hard_limits.pids, max(1, int(limits.pids))),
                output_bytes=min(hard_limits.output_bytes, max(1, int(limits.output_bytes))),
                source_bytes=min(hard_limits.source_bytes, max(1, int(limits.source_bytes))),
                stdin_bytes=min(hard_limits.stdin_bytes, max(1, int(limits.stdin_bytes))),
            )
        if len(source.encode("utf-8")) > limits.source_bytes:
            raise ValueError("Source exceeds the configured hard limit.")
        if len(stdin.encode("utf-8")) > limits.stdin_bytes:
            raise ValueError("Standard input exceeds the configured hard limit.")

        container_name = f"programming-runner-{uuid.uuid4().hex}"
        command = build_container_command(language, container_name, source, stdin)
        command[0] = self.docker_binary
        payload = json.dumps({"source": source, "stdin": stdin}, ensure_ascii=False).encode("utf-8")
        process: Any = None
        try:
            process = await asyncio.create_subprocess_exec(
                *command,
                stdin=asyncio.subprocess.PIPE,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            try:
                stdout, stderr = await asyncio.wait_for(
                    process.communicate(payload), timeout=self.timeout_seconds
                )
            except asyncio.TimeoutError:
                process.kill()
                await process.wait()
                return ExecutionResult("timeout", "", "Execution exceeded the 10-second time limit.", None, None)

            if len(stdout) > MAX_WRAPPER_BYTES:
                return ExecutionResult("resource_limit", "", "Execution result exceeded the response limit.", None, None)
            if process.returncode != 0:
                # Keep daemon diagnostics in private runner logs only; never return them to Discord.
                diagnostic = stderr.decode("utf-8", errors="replace")[:1000]
                log.error("Docker execution failed (exit=%s): %s", process.returncode, diagnostic)
                return ExecutionResult("failed", "", "The isolated execution environment failed.", None, process.returncode)
            try:
                result = json.loads(stdout.decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError):
                return ExecutionResult("failed", "", "The isolated execution environment returned an invalid result.", None, None)
            if not isinstance(result, dict):
                return ExecutionResult("failed", "", "The isolated execution environment returned an invalid result.", None, None)

            out = result.get("stdout", "")
            err = result.get("stderr", "")
            status = result.get("status", "failed")
            if not isinstance(out, str) or not isinstance(err, str) or not isinstance(status, str):
                return ExecutionResult("failed", "", "The isolated execution environment returned an invalid result.", None, None)
            combined = (out + err).encode("utf-8")
            if len(combined) > limits.output_bytes:
                remaining = limits.output_bytes
                out_bytes = out.encode("utf-8")[:remaining]
                remaining -= len(out_bytes)
                err_bytes = err.encode("utf-8")[:max(0, remaining)]
                out = out_bytes.decode("utf-8", errors="ignore")
                err = err_bytes.decode("utf-8", errors="ignore")
                status = "resource_limit"
            duration = result.get("duration_ms")
            exit_code = result.get("exit_code")
            if duration is not None and (type(duration) is not int or duration < 0):
                duration = None
            if exit_code is not None and type(exit_code) is not int:
                exit_code = None
            return ExecutionResult(status, out, err, duration, exit_code)
        except OSError:
            log.exception("Isolated execution runtime could not be started.")
            return ExecutionResult("failed", "", "The isolated execution runtime is unavailable.", None, None)
        finally:
            if process is not None:
                await self._cleanup(container_name)
